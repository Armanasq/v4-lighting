#!/usr/bin/env python3
"""Check the backend for HID LampArray devices, against Microsoft's own example of such a device.

    LAMPARRAY_SRC=<folder> /usr/bin/python3 tests/lamparray_check.py

Needs a C++ compiler. The folder has these files of github.com/microsoft/ArduinoHidForWindows, together 45 KB:
src/LampArrayReportDescriptor.h, src/LampArrayReports.h, src/Microsoft_HidLampArray.cpp, src/Microsoft_HidLampArray.h
and examples/LampArray/LampArray.ino. Without it the checks marked * are not run. No real device is opened: the driver
only sees folders in a temporary directory, and tests/support/fake_lamps.cpp runs Microsoft's code for them. The driver
alone is attacked by tests/native/lamparray_check.sh.

Pass criteria, written before the first run:
 keys      the USB key codes fit Linux's own table (hid_keyboard in drivers/hid/hid-input.c, copied below) and X11's
           codes, for all 104 keys that both know
 keyboard  a keyboard's lamps get the places of their keys in the frame, others follow after row 5, two lamps under one
           key share a place, and all are at the micrometers that were given
 rule      the shell test in the system rule, as udev would run it, opens Microsoft's descriptor and the real one of a
           BlackWidow V4, and none of a keyboard, a mouse, or a LampArray together with a keyboard. setup.lamp_arrays()
           decides the same for all of them
 find *    40 lights of 70 x 55 mm at 33 ms, as LampArray.ino says, the first at 3 x 8 mm and the last at 66 x 44 mm;
           the map comes from the device; the strip still shows the example's own blue
 draw *    every light of the strip has the color of its place in the frame
 speed *   40 different frames take 1.3 to 1.6 s: 33 ms each
 again *   the device is not opened a second time; after an error it is, once the hub has let it go
 release * the strip shows the example's own blue again, and nothing is sent after it
 trouble * no access: NotReady with the fix "access". Mute: NotReady, and not asked again for 30 s. Unplugged: OSError
           from draw(), and release() raises nothing
 left out  nothing is opened for ids that the app has its own driver for, or knows to be a risk
 hub *     through the hub the strip gets its colors, and lights() says map "device" and the words of `proof`
"""
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SOURCE = os.environ.get("LAMPARRAY_SRC")
if "V4_HIDRAW" not in os.environ:  # start again with the simulated device
    with tempfile.TemporaryDirectory() as folder:
        folder, env = Path(folder), {**os.environ}
        for name in ("run", "cache", "hidraw"):
            (folder / name).mkdir(mode=0o700)
        if SOURCE:
            fake, stubs = HERE / "tests/support/fake_lamps.cpp", folder / "stubs"
            stubs.mkdir()
            for name in ("Arduino.h", "Microsoft_HidDevice.h", "Adafruit_NeoPixel.h"):
                (stubs / name).write_text("")
            source = Path(SOURCE).resolve()
            (stubs / "Microsoft_HidForWindows.h").write_text(f'#include "{source}/Microsoft_HidLampArray.h"\n')
            # The Arduino tools declare the functions of an .ino file by themselves.
            (stubs / "all.cpp").write_text(f'#include "{fake}"\n#include "{source}/Microsoft_HidLampArray.cpp"\n'
                                           f'uint32_t lampArrayColorToNeoPixelColor(LampArrayColor);\n#include "{source}/LampArray.ino"\n#include "{fake}"\n')
            if (source / "Microsoft_HidDevice.h").exists():
                sys.exit(f"{source} must not have Microsoft_HidDevice.h: tests/support/fake_lamps.cpp stands in for it")
            subprocess.run(["g++", "-std=c++17", "-shared", "-fPIC", "-I", stubs, "-o", folder / "fake.so", stubs / "all.cpp", "-ldl"], check=True)
            env["LD_PRELOAD"] = str(folder / "fake.so")
        sys.exit(subprocess.run([sys.executable, "-B", __file__], timeout=60, env={
            **env, "V4_HIDRAW": f"{folder}/hidraw", "XDG_RUNTIME_DIR": f"{folder}/run", "XDG_CACHE_HOME": f"{folder}/cache"}).returncode)

sys.path.insert(0, str(HERE))
from v4.core.layout import NAMES, USAGES, X11_KEYS  # noqa: E402
from v4.devices import base  # noqa: E402
from v4.devices.backends import lamparray  # noqa: E402
from v4.devices.hub import Hub  # noqa: E402
from v4.system import setup  # noqa: E402

ROOT = Path(os.environ["V4_HIDRAW"])
results = []
# hid_keyboard[0..231] of Linux 6.8: USB code -> Linux key code. X11's codes are 8 higher. 0 and 240 are "none" and "unknown".
LINUX = [int(n) for n in """0 0 0 0 30 48 46 32 18 33 34 35 23 36 37 38 50 49 24 25 16 19 31 20 22 47 17 45 21 44 2 3
4 5 6 7 8 9 10 11 28 1 14 15 57 12 13 26 27 43 43 39 40 41 51 52 53 58 59 60 61 62 63 64 65 66 67 68 87 88 99 70 119 110 102
104 111 107 109 106 105 108 103 69 98 55 74 78 96 79 80 81 75 76 77 71 72 73 82 83 86 127""".split()]
LINUX = {**dict(enumerate(LINUX)), **dict(enumerate([29, 42, 56, 125, 97, 54, 100, 126], 224))}
KEYBOARD = bytes.fromhex("05010906a101050719e029e71500250175019508810295017508810119002965150025657508950681 00c0".replace(" ", ""))
MOUSE = bytes.fromhex("05010902a1010901a100050919012905150025017501950581029501750381010930093116008026ff7f751095028106c0c0")


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def plug(descriptor, name="hidraw9", vendor="0000239A", product="000080CE", title="Maker\tMaker Light  Bar"):
    folder = ROOT / name
    subprocess.run(["rm", "-rf", folder], check=True)
    (folder / "device").mkdir(parents=True)
    (folder / "device/uevent").write_text(f"HID_ID=0003:{vendor}:{product}\nHID_NAME={title}\nHID_PHYS=usb-1/input{name[6:]}\n")
    (folder / "device/report_descriptor").write_bytes(descriptor)
    (folder / "node").touch()
    lamparray._later.clear()
    return folder


def sent(folder):
    """[(time in s, report), ...]"""
    data, found, at = (folder / "sent").read_bytes() if (folder / "sent").exists() else b"", [], 0
    while at < len(data):
        ns, size = struct.unpack_from("=qq", data, at)
        found.append((ns / 1e9, data[at + 16:at + 16 + size]))
        at += 16 + size
    return found


def strip(folder):
    data = (folder / "strip").read_bytes()
    return [data[i + 1:i + 4] for i in range(0, len(data), 4)]


def problem(job):
    try:
        return job()
    except (base.NotReady, OSError) as error:
        return error


# keys
by_x11 = {usage: X11_KEYS.get(LINUX[usage] + 8) for usage in USAGES if usage in LINUX}
wrong = [usage for usage, place in by_x11.items() if place != USAGES[usage]]
check("keys", not wrong and len(by_x11) == len(USAGES) == 105, f"{len(by_x11)} codes, wrong: {[hex(u) for u in wrong]}")

# keyboard: A, Esc, two under Space, one without a key, as (x, y, z, purposes, latency, key, programmable) in um
lamps = [(60_000, 90_000, 0, 1, 4000, 4, 1), (20_000, 10_000, 0, 1, 4000, 0x29, 1), (150_000, 130_000, 0, 1, 4000, 0x2C, 1),
         (180_000, 130_000, 0, 1, 4000, 0x2C, 1), (0, 70_000, 0, 2, 4000, 0, 1)]
device, cells = lamparray.shape("1:1", "K", (5, 440_000, 140_000, 40_000, 1, 8000), lamps)
at = {(led.row, led.column): led.points for led in device.leds}
check("keyboard", cells == [NAMES["A"], NAMES["Esc"], NAMES["Space"], NAMES["Space"], (6, 0)] and (device.rows, device.columns) == (7, 23)
      and at == {NAMES["A"]: ((60, 90),), NAMES["Esc"]: ((20, 10),), NAMES["Space"]: ((150, 130), (180, 130)), (6, 0): ((0, 70),)}
      and (device.kind, device.width, device.height) == ("keyboard", 440, 140), f"{cells}")

# rule. udev replaces %S%p by the folder of the device and $$ by $
REAL = bytes((HERE / "tests/native/lamparray_check.c").read_text().split("RAZER[] = ")[1].split(";")[0].encode())
REAL = bytes(int(h, 16) for h in re.findall(r"\\x(..)", REAL.decode()))
descriptors = {"real": (REAL, True), "keyboard": (KEYBOARD, False), "mouse": (MOUSE, False), "with keys after": (REAL + KEYBOARD, False),
               "with keys before": (KEYBOARD + REAL, False), "with a mouse": (REAL + MOUSE, False), "empty": (b"", False)}
if SOURCE:
    text = re.sub(r"//.*", "", (Path(SOURCE) / "LampArrayReportDescriptor.h").read_text().split("PROGMEM =")[1])
    MICROSOFT = bytes(int(h, 16) for h in re.findall(r"0x(..)", text))
    descriptors["Microsoft's"] = (MICROSOFT, True)
line = next(l for l in setup.ROOT_SCRIPT.read_text().splitlines() if l.startswith("PROGRAM=="))
command = re.fullmatch(r'PROGRAM=="/bin/sh -c \'(.*)\'", TAG\+="uaccess"', line)[1].replace("$$", "$")
answers = {}
for name, (descriptor, _) in descriptors.items():
    folder = plug(descriptor)
    opened = subprocess.run(["/bin/sh", "-c", command.replace("%S%p", str(folder))]).returncode == 0
    answers[name] = opened, len(setup.lamp_arrays()) == 1
check("rule", len(REAL) == 327 and all(answers[name] == (wanted, wanted) for name, (_, wanted) in descriptors.items()), f"{answers}")

# left out
folder = plug(REAL, vendor="00001532", product="00000287")
check("left out", len(setup.lamp_arrays()) == 1 and lamparray.find(set(), {}) == [] and not (folder / "sent").exists(), "1532:0287 is left to its own driver")

if not SOURCE:
    print("NOT RUN   find draw speed again release trouble hub: they need LAMPARRAY_SRC, see the top of this file")
else:
    subprocess.run(["rm", "-rf", folder], check=True)
    BLUE = [bytes((0, 0, 1))] * 40  # their fill() leaves out the last one until loop() runs
    folder = plug(MICROSOFT)
    light, = lamparray.find(set(), {})
    d, spots = light.device, [led.points[0] for led in light.device.leds]
    check("find", (d.id, d.name, d.kind, d.width, d.height, len(d.leds)) == ("239a:80ce", "Maker Light Bar", "other", 70, 55, 40)
          and spots[0] == (3, 8) and spots[-1] == (66, 44) and light.map == "device" and light.fps == 30 and light.lead == .004
          and [r for _, r in sent(folder)] == [b"\2\0\0"] and strip(folder)[:39] == BLUE[:39],
          f"{d.name}, {d.kind}, {d.width:g} x {d.height:g} mm, {len(d.leds)} lights in {d.rows} x {d.columns}, {light.fps} fps")

    def frame(n):
        return bytes((i * 7 + n * 31) & 255 for i in range(3 * d.rows * d.columns))

    def right(n):
        return [frame(n)[(i := 3 * (led.row * d.columns + led.column)):i + 3] for led in d.leds] == strip(folder)
    light.draw(frame(1))
    check("draw", right(1), f"{len(sent(folder)) - 1} reports")
    start = time.monotonic()
    good = 0
    for n in range(40):
        light.draw(frame(n + 2))
        good += right(n + 2)
    took = time.monotonic() - start
    check("speed", 1.3 <= took <= 1.6 and good == 40, f"40 frames in {took:.2f} s, {good} right")
    check("again", lamparray.find(set(), {}) == [] and lamparray.find({d.id}, {}) == [])
    count = len(sent(folder))
    light.release()
    check("release", [r.hex() for _, r in sent(folder)[count:]] == ["0601"] and strip(folder)[:39] == BLUE[:39], f"{[r.hex() for _, r in sent(folder)[count:]]}")

    os.chmod(folder / "node", 0)
    no_access = problem(lambda: lamparray.find(set(), {}))
    os.chmod(folder / "node", 0o600)
    (folder / "mute").touch()
    mute, then = problem(lambda: lamparray.find(set(), {})), problem(lambda: lamparray.find(set(), {}))
    (folder / "mute").unlink()
    lamparray._later.clear()
    light, = lamparray.find(set(), {})
    (folder / "gone").touch()
    gone = problem(lambda: light.draw(frame(3)))
    light.release()
    (folder / "gone").unlink()
    back = lamparray.find(set(), {})
    back[0].release()
    check("trouble", getattr(no_access, "fix", 0) == "access" and isinstance(mute, base.NotReady) and then == [] and isinstance(gone, OSError)
          and len(back) == 1, f"{no_access} | {mute} | {gone}")

    hub = Hub({}, {"lamparray": lamparray.find})
    until = time.monotonic() + 5
    while time.monotonic() < until and not hub.devices:
        time.sleep(.02)
    for n in range(60):
        hub.draw({d.id: frame(n)})
        time.sleep(1 / 60)
    time.sleep(.2)
    lights, ok = hub.lights(), right(59)
    hub.close()
    check("hub", ok and lights[d.id]["map"] == "device" and lights[d.id]["proof"] == lamparray.LampArray.proof and strip(folder)[:39] == BLUE[:39], f"{lights}")

print("LampArray check:", "PASS" if all(results) else "FAIL")
sys.stdout.flush()
os._exit(not all(results))  # at a normal exit Microsoft's destructor frees one buffer twice; a real device never gets there
