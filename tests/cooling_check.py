#!/usr/bin/env python3
"""Checks the temperatures and the speeds of fans and pumps, from folders like those of hwmon in /sys to the command line, the window and the
bytes that a made-up light gets. Nothing of this computer is read or judged, and nothing is written outside a temporary folder.

    python3 tests/cooling_check.py [part ...]          V4_SHOTS=/some/folder also saves a picture of the page

What each part must show stands in its docstring, written before its first run."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import signals_check as base  # noqa: E402  its made-up lights and service. In a part it also points HOME and the rest into the part's folder

from v4.core import signals  # noqa: E402
from v4.system import sensors  # noqa: E402

PARTS = {}


def part(function):
    PARTS[function.__name__] = function
    return function


def chip(number, name, at, files=None):
    """/sys/class/hwmon/hwmon<number> of a chip that sits at `at` below /sys/devices, as the kernel links it."""
    system = sensors.SYS
    there, seen = system / "devices" / at, system / f"class/hwmon/hwmon{number}"
    there.mkdir(parents=True, exist_ok=True)
    base.put(seen / "name", name + "\n")
    if not (seen / "device").is_symlink():
        (seen / "device").symlink_to(there)
    for file, said in (files or {}).items():
        base.put(seen / file, f"{said}\n")
    return seen


def rows():
    return {(row["device"], row["label"]): (row["value"], row["unit"]) for row in sensors.hardware()}


def names():
    return {(row["device"], row["label"]): row["name"] for row in sensors.hardware()}


@part
def smoke():
    """One chip, to the values that the command line prints. temp1_input 45000 is in millidegrees (Documentation/hwmon/sysfs-interface), so 45.0 °C;
    fan1_input 1200 is in turns a minute already."""
    base.linux()
    chip(0, "coretemp", "platform/coretemp.0", {"temp1_input": 45000, "temp1_label": "Package id 0", "fan1_input": 1200})
    found = rows()
    want = {("coretemp", "Package id 0"): (45.0, "°C"), ("coretemp", "fan 1"): (1200, "rpm")}
    return found == want, f"{found}"


@part
def files():
    """Worked out by hand. A text that is no number, an empty file, a file that can't be read (a folder), -128000 and 200000 millidegrees, 65535 and -1
    turns, and a sensor whose fault file says 1 give no value, never 0; 0 turns and 0 degrees are real and stay. A flow sensor among the fans keeps the
    unit of its label (aquacomputer_d5next: "Flow speed [dL/h]"), and its 603 is not judged as turns. A chip whose device sleeps is not read. A file
    that is gone takes its row with it, and no other. Two chips of one name are "nvme 1" and "nvme 2", by where they sit, with 30.0 and 40.0."""
    base.linux()
    bad = chip(0, "nct6775", "platform/nct6775.656", {
        "temp1_input": "junk", "temp2_input": "", "temp3_input": -128000, "temp4_input": 200000, "temp5_input": 40000, "temp5_fault": 1, "temp6_input": 0,
        "temp7_input": "nan", "temp9_input": "9" * 400, "temp10_input": 21500, "fan1_input": 65535, "fan2_input": -1, "fan3_input": 0})
    (bad / "temp8_input").mkdir()
    chip(1, "d5next", "pci0000:00/0000:00:14.0/usb1/1-3/1-3:1.1/0003:0C70:F00E.0002", {"fan1_input": 4800, "fan1_label": "Pump speed",
         "fan2_input": 603, "fan2_label": "Flow speed [dL/h]"})
    asleep = chip(2, "amdgpu", "pci0000:00/0000:03:00.0", {"temp1_input": 50000})
    base.put(sensors.SYS / "devices/pci0000:00/0000:03:00.0/power/runtime_status", "suspended\n")
    chip(3, "nvme", "pci0000:00/0000:00:06.0/0000:02:00.0/nvme/nvme0", {"temp1_input": 40000, "temp1_label": "Composite"})
    chip(4, "nvme", "pci0000:00/0000:00:1d.0/0000:01:00.0/nvme/nvme1", {"temp1_input": 30000, "temp1_label": "Composite"})
    found = rows()
    board = [found["nct6775", f"temperature {n}"][0] for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)] + [found["nct6775", f"fan {n}"][0] for n in (1, 2, 3)]
    want = [None, None, None, None, None, 0.0, None, None, None, 21.5, None, None, 0]
    cooler = [found["d5next", "Pump speed"], found["d5next", "Flow speed"]]
    two = [found["nvme 1", "Composite"][0], found["nvme 2", "Composite"][0]]
    sleeping = found["amdgpu", "temperature 1"][0]
    order = [label for device, label in found if device == "nct6775"]
    (asleep / "temp1_input").unlink()
    (bad / "temp10_input").unlink()
    after = rows()
    gone = set(found) - set(after)
    good = (board == want and cooler == [(4800, "rpm"), (603, "dL/h")] and two == [40.0, 30.0] and sleeping is None
            and order.index("temperature 2") < order.index("temperature 10") and gone == {("nct6775", "temperature 10"), ("amdgpu", "temperature 1")}
            and sensors.read(sensors.Linux(), {"hw.no.such.temp1"}) == {})
    return good, f"board {board}, cooler {cooler}, two {two}, asleep {sleeping}, gone {sorted(gone)}"


@part
def restart():
    """A restart deals the numbers anew: hwmonN, nvmeN, the number of a HID device (.0002 to .0011), of a USB bus and of an I2C adapter. Where the
    devices sit is the same, so every name stays with its value: two nvme of one name, two coolers of one kind on two ports, a memory chip on I2C."""
    def boot(shift):
        shutil.rmtree(sensors.SYS, ignore_errors=True)
        pci, usb = "pci0000:00/0000:00:", 1 + shift
        hwmon = (lambda n: n) if not shift else (lambda n: 9 - n)
        chip(hwmon(0), "nvme", f"{pci}06.0/0000:02:00.0/nvme/nvme{shift}", {"temp1_input": 40000})
        chip(hwmon(1), "nvme", f"{pci}1d.0/0000:01:00.0/nvme/nvme{1 - shift}", {"temp1_input": 30000})
        for n, port in ((2, 3), (3, 4)):
            chip(hwmon(n), "kraken", f"{pci}14.0/usb{usb}/{usb}-{port}/{usb}-{port}:1.1/0003:1E71:3008.{7 * shift + port:04X}", {"fan1_input": 1000 * port})
        chip(hwmon(4), "spd5118", f"{pci}1f.4/i2c-{shift}/{shift}-0050", {"temp1_input": 36000})
    base.linux()
    boot(0)
    before = {row["name"]: row["value"] for row in sensors.hardware()}
    boot(1)
    after = {row["name"]: row["value"] for row in sensors.hardware()}
    fit = all(signals.hardware(name) and len(name) <= 40 and set(name) <= set("abcdefghijklmnopqrstuvwxyz0123456789_.-") for name in before)
    good = before == after and len(before) == 5 and sorted(before.values()) == [30.0, 36.0, 40.0, 3000, 4000] and fit
    return good, f"{before}" + ("" if before == after else f", after {after}")


@part
def follow():
    """A layer that follows the 65.0 °C of a made-up chip as a bar from 30 to 100 °C lights the lights up to half of the keyboard. With the file full of
    nonsense the layer does not show, and after it says 100 °C every light is on. No program can set a signal under such a name."""
    base.linux()
    seen = chip(0, "coretemp", "platform/coretemp.0", {"temp1_input": 65000, "temp1_label": "Package id 0"})
    name = sensors.hardware()[0]["name"]
    keyboard = base.Seen(base.KB)
    service, run = base.serving([{**base.WHITE, "signal": {"name": name, "as": "bar"}}], keyboard)

    def lit(said):
        base.put(seen / "temp1_input", said)
        run(3)
        on = set(base.lit(keyboard.frames[-1][1]))  # of the cells of the frame, which are more than the keyboard's lights
        return sum(led.row * base.KB.columns + led.column in on for led in base.KB.leds)
    half, nothing, every = lit("65000"), lit("junk"), lit("100000")
    reading = service.readings.get(name)
    try:
        service.programs._signal({"name": name, "value": 1}, time.monotonic())
        refused = ""
    except base.programs.Refused as why:
        refused = str(why)
    count = len(base.KB.leds)
    good = (count * .3 < half < count * .7 and nothing == 0 and every == count and reading and reading["label"] == "coretemp: Package id 0"
            and reading["unit"] == "°C" and "computer" in refused)
    return good, f"{half}, {nothing} and {every} of {count} lights, {reading}, a program: {refused!r}"


@part
def command():
    """`v4lighting.py --sensors` prints a line for every value, with "no reading" for the file that holds nonsense, and ends with code 0."""
    base.linux()
    chip(0, "coretemp", "platform/coretemp.0", {"temp1_input": 45000, "temp1_label": "Package id 0", "temp2_input": "junk", "fan1_input": 1200})
    code = (f"import sys, runpy; sys.base_prefix = sys.prefix  # the launcher must not start itself anew with another Python\n"
            f"sys.path.insert(0, {str(base.ROOT)!r}); from pathlib import Path; from v4.system import sensors; sensors.SYS = Path({str(sensors.SYS)!r});"
            f"sys.argv = ['v4lighting.py', '--sensors']; runpy.run_path({str(base.ROOT / 'v4lighting.py')!r}, run_name='__main__')")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    lines = [" ".join(line.split()) for line in done.stdout.splitlines()]
    want = ["coretemp", "Package id 0 45.0 °C hw.coretemp.", "temperature 2 no reading hw.coretemp.", "fan 1 1200 rpm hw.coretemp."]
    good = done.returncode == 0 and len(lines) == 4 and all(line.startswith(start) for line, start in zip(lines, want))
    return good, f"{lines} {done.stderr[-300:]}"


@part
def page():
    """The page Cooling, off screen. It shows every value by device, with the processor first and in words beside the name of its chip, and follows a file that changes within 2 s. A value whose file is gone says "no
    reading", not the old number. It reads about once a second while it is seen and not at all on another page. A signal of the chip is in the list of
    what an effect can follow. As on Windows, it says that this isn't available there, and reads nothing."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ["V4_DATA"] = str(base.TMP / "app")
    from v4.core import ipc
    from v4.devices import catalog
    ipc.start_service = lambda: None
    catalog.connected = lambda: []
    base.linux()
    seen = chip(0, "coretemp", "platform/coretemp.0", {"temp1_input": 45000, "temp1_label": "Package id 0", "temp2_input": "junk", "temp2_label": "Core 0"})
    chip(1, "kraken", "pci0000:00/0000:00:14.0/usb1/1-3", {"fan1_input": 2450, "fan1_label": "Pump speed"})
    real, asked = sensors.hardware, []
    sensors.hardware = lambda: asked.append(1) or real()
    from PySide6 import QtCore
    from v4.window import app
    problems = []
    QtCore.qInstallMessageHandler(lambda kind, where, text: problems.append(text) if kind != QtCore.QtMsgType.QtDebugMsg and ".qml" in text else None)
    application = app.application()
    view, bridge = app.window()
    view.show()

    def spin(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            bridge.tick()
            application.processEvents()
            time.sleep(.02)

    def texts(item=None):
        item = item or view.rootObject()
        own = [item.property("text")] if item.isVisible() and item.property("text") and item.metaObject().className().startswith(("QQuickText", "Txt")) else []
        return own + [text for child in item.childItems() for text in texts(child)]
    spin(.5)
    asked.clear()
    view.rootObject().setProperty("place", "cooling")
    spin(3.2)
    times, first = len(asked), texts()
    if folder := os.environ.get("V4_SHOTS"):
        view.grabWindow().save(f"{folder}/cooling.png")
    base.put(seen / "temp1_input", "61500")
    (seen / "temp2_input").unlink()
    (sensors.SYS / "class/hwmon/hwmon1/fan1_input").unlink()
    spin(2)
    second = texts()
    listed = [label for label in view.rootContext().contextProperty("F")._names() if "coretemp" in label or "kraken" in label]
    view.rootObject().setProperty("place", "gear")
    spin(.3)
    asked.clear()
    spin(2.2)
    elsewhere = len(asked)
    sensors.WINDOWS = True
    view.rootObject().setProperty("place", "cooling")
    spin(1.5)
    windows = [text for text in texts() if "Windows" in text]
    good = (all(text in first for text in ("Processor (coretemp)", "Whole processor", "45.0 °C", "no reading", "kraken", "Pump speed", "2450 rpm")) and 3 <= times <= 5
            and first.index("Processor (coretemp)") < first.index("kraken") and "61.5 °C" in second and "2450 rpm" not in second and second.count("no reading") == 2 and listed == ["kraken: Pump speed", "Processor (coretemp): Whole processor", "Processor (coretemp): Core 0"]  # by where they sit: pci before platform
            and not elsewhere and not asked and len(windows) == 1 and "available on Windows yet" in windows[0] and not problems)
    view.setSource(QtCore.QUrl())
    return good, f"read {times} times in 3.2 s, {elsewhere} elsewhere, {listed}, shown {[t for t in second if 'rpm' in t or '°C' in t or t == 'no reading']}, {windows} {problems[:3]}"


def main():
    wanted = sys.argv[1:] or list(PARTS)
    if set(wanted) - set(PARTS):
        sys.exit(f"Parts: {', '.join(PARTS)}")
    bad = []
    for name in wanted:
        folder = Path(tempfile.mkdtemp(prefix="v4c-"))
        (folder / "rt").mkdir(mode=0o700)
        try:
            done = subprocess.run([sys.executable, __file__, "--part", name], env={**os.environ, "V4_CHECK": str(folder)}, capture_output=True, text=True, timeout=180)
            said = done.stdout.strip() or "FAIL  " + "\n".join(done.stderr.strip().splitlines()[-6:] or ["it said nothing"])
        except subprocess.TimeoutExpired:
            said = "FAIL  not over after 180 s"
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        bad += [] if said.startswith("PASS") else [name]
        print(f"{said[:6]}{name:<9} {said[6:]}", flush=True)
    print("Cooling check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
    sys.exit(bool(bad))


if __name__ == "__main__":
    if sys.argv[1:2] != ["--part"]:
        main()
    ok, detail = PARTS[sys.argv[2]]()
    print(f"{'PASS' if ok else 'FAIL'}  {detail}", flush=True)
    os._exit(0)
