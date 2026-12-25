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
 others    real descriptors of public reports (tests/support/lamp_descriptors.json) in which something else shares the
           interface: opened if nothing there can report keys or a mouse, and then the driver finds its six reports. 27
           made-up ones, each with one thing after or before a real LampArray: keys and mice in every way that the HID
           standard has to write them are refused; bytes that only look like it are not. Rule, app and driver agree
 pointers  (added after a review) a touchpad, a touch screen, a pen, a pointer that is not called a mouse, and X and Y in an application
           of a maker, each before and after a real LampArray: refused by rule, app and driver. The same numbers on a page of a maker, or in
           a value, are not
 places    colors for three lamps go where these descriptors say, counted by hand: on a BlackWidow V4, which has no intensity,
           and on a Legion Pro 7, which names the colors of two lamps in a report that has places for eight
 damaged   600 real and made-up descriptors with random changes: the rule and the app always decide the same
 alike     (added after a review) two of one model: the first is unplugged and comes back in a port that sorts last. It is lit at once, under
           its own id, while the second keeps its id and is not opened again. Also for the drivers on hid_light.h
 find *    40 lights of 70 x 55 mm at 33 ms, as LampArray.ino says, the first at 3 x 8 mm and the last at 66 x 44 mm;
           the map comes from the device; the strip still shows the example's own blue
 draw *    every light of the strip has the color of its place in the frame
 speed *   40 different frames take 1.3 to 1.6 s: 33 ms each
 again *   the device is not opened a second time; after an error it is, once the hub has let it go
 release * the strip shows the example's own blue again, and nothing is sent after it
 trouble * no access: NotReady with the fix "access". Mute: NotReady, and not asked again for 30 s, but the same reason is given again (nothing at
           first; since 4be4f5a the message stays until the next try). Unplugged: OSError from draw(), and release() raises nothing
 asked     (this and the next three added on 25 December 2026, before they were built) one that is not on USB, over Bluetooth or inside a laptop, is not
           opened until its number is among the untried products that the user switched on, and says so. One on USB is, as before. Taken off that
           list, refused() gives a reason. The list of the Add page offers just these two
 left      048d:c193 and 048d:c195, which take the colors and show none, are never opened, also if they are switched on, and the reason is given
 noted     its number is on the disk, in the user's own folder, before the first report that takes it over, and gone after it was given back. If giving
           back failed it stays. Asking where its lights are is not taking it over
 back      what a crash left (on the disk, not open here) is given back by give_back() and by the next look, with one release and no color, also if
           it must not be lit now; if that fails, not again for 30 s. One that is lit is left alone, and one that is not there stays on the disk.
           The service does it at its start, also with the lights off
 left out  nothing is opened for ids that the app has its own driver for, or knows to be a risk
 hub *     through the hub the strip gets its colors, and lights() says map "device" and the words of `proof`
"""
import ctypes
import json
import os
import random
import re
import struct
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SOURCE = os.environ.get("LAMPARRAY_SRC")
if "V4_HIDRAW" not in os.environ:  # start again with the simulated device
    with tempfile.TemporaryDirectory() as folder:
        folder, env = Path(folder), {**os.environ}
        for name in ("run", "cache", "hidraw", "config"):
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
            **env, "V4_HIDRAW": f"{folder}/hidraw", "XDG_RUNTIME_DIR": f"{folder}/run", "XDG_CACHE_HOME": f"{folder}/cache", "XDG_CONFIG_HOME": f"{folder}/config"}).returncode)

sys.path.insert(0, str(HERE))
from v4.core.layout import NAMES, USAGES, X11_KEYS  # noqa: E402
from v4.devices import base, catalog, untried  # noqa: E402
from v4.devices.backends import hid, lamparray  # noqa: E402
from v4.devices.hub import Hub  # noqa: E402
from v4.devices.products import families  # noqa: E402
from v4.system import setup  # noqa: E402

ROOT = Path(os.environ["V4_HIDRAW"])
untried.PROC = ROOT  # not the OpenRGB that runs on this computer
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

# others. The driver is asked through a copy that exports the function which reads a description
(ROOT / "ask.c").write_text(f"""#include <string.h>
#include <sys/ioctl.h>
static unsigned char *sent_to;
static int keep(int fd, unsigned long request, const void *report) {{
    (void)fd;
    memcpy(sent_to, report, _IOC_SIZE(request));
    sent_to += 64;
    return (int)_IOC_SIZE(request);
}}
#define ioctl(fd, request, report) keep(fd, request, report)
#include "{setup.PACKAGE}/native/lamparray.c"
int show(uint8_t *data, size_t size, const uint8_t *rgb, uint8_t *out) {{ /* three lamps with 255 levels, each report in 64 bytes */
    static struct la_device d;
    memset(&d, 0, sizeof d);
    int error = understand(&d.layout, data, size);
    d.count = 3;
    for (int i = 0; i < 3; i++) d.lamp[i] = (struct lamp){{.value[PROGRAMMABLE] = 1, .level = {{255, 255, 255, 1}}}};
    sent_to = out;
    return error ? error : frame(&d, rgb, 9);
}}
int ask(uint8_t *data, size_t size, int *sizes) {{
    static struct layout l;
    int error = understand(&l, data, size), kinds[] = {{ATTRIBUTES, REQUEST, RESPONSE, UPDATE, CONTROL}};
    for (int i = 0; i < 5; i++) sizes[i] = l.report[kinds[i]].size;
    return error;
}}""")
subprocess.run(["gcc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC", "-o", ROOT / "ask.so", ROOT / "ask.c"], check=True)
ask, show = ctypes.CDLL(str(ROOT / "ask.so")).ask, ctypes.CDLL(str(ROOT / "ask.so")).show


def driver(descriptor):
    sizes = (ctypes.c_int * 5)()
    return [*sizes] if not ask(ctypes.create_string_buffer(descriptor, len(descriptor)), ctypes.c_size_t(len(descriptor)), sizes) else None


def rule(descriptor):
    (ROOT / "ask.bin").write_bytes(descriptor)
    return subprocess.run(["/bin/sh", "-c", command.replace("%S%p/device/report_descriptor", str(ROOT / "ask.bin"))], stderr=subprocess.DEVNULL).returncode == 0


VENDOR = "0600ff0901a101 %s 7508 9501 8102 c0"  # an application of a maker, with the usages of one input in it
SHARED = {  # what stands next to the LampArray, and whether it may be opened
    "volume keys": ("050c0901a101 85f0 19b529b7 150025017501 9503 8102 c0", True), "power button": ("05010980a101 85f0 0981 7508 9501 8102 c0", True),
    "maker's channel": (VENDOR % "0902", True), "usage 6 of a maker": (VENDOR % "0906", True), "0507 in a number": (VENDOR % "260507 0901", True),
    "05010906 in a number": (VENDOR % "2705010906 0901", True), "maker's keyboard-like application": ("0600ff0906a101c0", True),
    "keyboard": (KEYBOARD.hex(), False), "keypad": ("05010907a101c0", False), "mouse": (MOUSE.hex(), False), "keys of a maker": (VENDOR % "05071904291d", False),
    "page in two bytes": (VENDOR % "0607001904291d", False), "page in four bytes": (VENDOR % "07070000001904291d", False), "page above 16 bits": (VENDOR % "07070001001904291d", False),
    "long usage": (VENDOR % "0b04000700", False), "long usages, a range": (VENDOR % "1b040007002b1d000700", False), "range over page 7": (VENDOR % "1bffff06002b1d000700", False),
    "page after the usage": (VENDOR % "09040507", False), "keyboard, page after": ("09060501a101c0", False), "keyboard, long": ("0b06000100a101c0", False),
    "keyboard, usage in two bytes": ("05010a0600a101c0", False), "keyboard, usage in a range": ("050119062907a101c0", False), "page 7 that was saved": ("0507a40600ffb40904", False),
    "saved state": ("a4b4", False), "long item": ("fe0200aabb", False), "cut": ("050c09", False), "a second LampArray": ("05590901a101c0", None)}
wrong, real = [], json.loads((HERE / "tests/support/lamp_descriptors.json").read_text())
for entry in real:
    data = bytes.fromhex(entry["descriptor"])
    if (rule(data), setup.lamps(data), driver(data) in ([23, 3, 29, 51, 2], [23, 3, 28, 43, 2])) != (entry["opened"],) * 3:
        wrong.append((entry["name"], rule(data), setup.lamps(data), driver(data)))
for name, (more, wanted) in SHARED.items():
    more = bytes.fromhex(more)
    for data in (REAL + more, more + REAL) if name != "cut" else (REAL + more,):
        if wanted is None:  # nothing to type there, but the driver can't tell which one is meant
            wanted_all = True, True, None
        else:
            wanted_all = wanted, wanted, driver(REAL) if wanted else None
        if (rule(data), setup.lamps(data), driver(data)) != wanted_all:
            wrong.append((name, rule(data), setup.lamps(data), driver(data)))
same_number = REAL + bytes.fromhex("0600ff0901a1018504090275089508b102c0")  # a report of the maker with the number of the lamps' update
wrong += [("same report number", driver(same_number))] * (driver(same_number) is not None)
check("others", not wrong and len(real) == 6 and len(SHARED) == 27 and driver(REAL) == [23, 3, 29, 51, 2], f"{len(real)} real, {len(SHARED)} made up, wrong: {wrong}")

POINTERS = {
    "touchpad": ("050d0905a101 0922a100 0942 7508 9501 8102 c0 c0", False), "touch screen": ("050d0904a101c0", False), "pen": ("050d0902a101c0", False), "touchpad, long": ("0b05000d00a101c0", False),
    "touchpad, page after": ("0905050da101c0", False), "fingers of a maker": (VENDOR % "050d0951", False), "page in two bytes": (VENDOR % "060d000922", False),
    "pointer": ("05010901a101 7508 9501 8102 c0", False), "X and Y of a maker": (VENDOR % "050109300931", False), "Y, long": (VENDOR % "0b31000100", False),
    "a maker's 1 and 30": (VENDOR % "09010930", True), "0d in a number": (VENDOR % "25050d 0901".replace("25050d", "26050d"), True), "page 0d of a maker": ("060dff0905a101c0", True),
    "page 1301": (VENDOR % "0601130901", True)}
wrong = []
for name, (more, wanted) in POINTERS.items():
    more = bytes.fromhex(more)
    for data in REAL + more, more + REAL:
        got = rule(data), setup.lamps(data), driver(data) == driver(REAL)
        wrong += [(name, got)] * (got != (wanted,) * 3)
check("pointers", not wrong, f"{len(POINTERS)} made up, wrong (rule, app, driver): {wrong}")

# places
def shown(name):
    data, = [bytes.fromhex(entry["descriptor"]) for entry in real if name in entry["name"]]
    out = ctypes.create_string_buffer(256)
    return show(ctypes.create_string_buffer(data, len(data)), ctypes.c_size_t(len(data)), bytes(range(1, 10)), out), out.raw


# number 6: autonomous mode off. Number 4: how many lamps, last report, 8 lamps of two bytes, then colors: three bytes each
razer = shown("volume keys") == (0, (b"\6\0".ljust(64, b"\0") + (b"\4\3\1" + b"\0\0\1\0\2\0".ljust(16, b"\0") + bytes(range(1, 10))).ljust(64, b"\0")).ljust(256, b"\0"))
# and four bytes each, with the intensity at 1 of 1. The third lamp comes in a second report
legion = shown("Legion") == (0, (b"\6\0".ljust(64, b"\0") + (b"\4\2\0" + b"\0\0\1\0".ljust(16, b"\0") + b"\1\2\3\1\4\5\6\1").ljust(64, b"\0")
                                 + (b"\4\1\1" + b"\2\0".ljust(16, b"\0") + b"\7\10\11\1").ljust(64, b"\0")).ljust(256, b"\0"))
check("places", razer and legion, f"without intensity {razer}, two of eight {legion}")

# damaged
chance, differ, opened = random.Random(1), [], 0
pool = [bytes.fromhex(entry["descriptor"]) for entry in real] + [REAL + bytes.fromhex(more) for more, _ in SHARED.values()]
for i in range(600):
    data = bytearray(pool[i % len(pool)])
    for _ in range(chance.randint(1, 3)):
        at = chance.randrange(len(data))
        data[at:at + chance.choice((0, 1, 1))] = bytes(chance.choice((chance.randrange(256), 5, 7, 9, 1, 6)) for _ in range(chance.choice((0, 1, 1, 2))))
    opened += rule(bytes(data))
    if rule(bytes(data)) != setup.lamps(bytes(data)):
        differ.append(data.hex())
check("damaged", not differ and 60 < opened < 540, f"{opened} of 600 opened by both, different: {differ[:1]}")

# left out
folder = plug(REAL, vendor="00001532", product="00000287")
check("left out", len(setup.lamp_arrays()) == 1 and lamparray.find(set(), {}) == [] and not (folder / "sent").exists(), "1532:0287 is left to its own driver")

# alike
class Opened:
    def __init__(self, driver, id, name, node):
        self.id, self.node = id, node


def two(kind, plug_one, find):
    """Ids and nodes before, without the first, and with it in the last port."""
    for name in ("hidraw3", "hidraw5"):
        plug_one(name)
    before = find(set())
    subprocess.run(["rm", "-rf", ROOT / "hidraw3"], check=True)
    known = {id for id, node in before if node != "hidraw3"}
    without = find(known)
    plug_one("hidraw7")
    after = find(known)
    for name in ("hidraw5", "hidraw7"):
        subprocess.run(["rm", "-rf", ROOT / name], check=True)
    return kind, before, without, after


def lit(known):
    real, lamparray.LampArray = lamparray.LampArray, Opened
    try:
        found = sorted((light.id, light.node.parent.name) for light in lamparray.find(known, {}))
    finally:
        lamparray.LampArray = real
    lamparray._open -= {ROOT / "hidraw3/node"}  # what release() does
    return found


subprocess.run(["rm", "-rf", *ROOT.glob("hidraw*")], check=True)
lamparray._open.clear()
runs = [two("LampArray", lambda name: plug(REAL, name), lit),
        two("hid_light.h", lambda name: (plug(MOUSE, name, "00001E71", "00002001") / "device/uevent").write_text(f"HID_ID=0003:00001E71:00002001\nHID_NAME=HUE 2\nHID_PHYS=usb-{name[6:]}/input0\n"),
            lambda known: sorted((id, node.parent.name) for id, _, node, _ in hid.connected() if id not in known))]
lamparray._open.clear()
check("alike", all([node for _, node in before] == ["hidraw3", "hidraw5"] and without == [] and after == [(before[0][0], "hidraw7")] for _, before, without, after in runs), f"{runs}")

# asked, left, noted, back: with a driver that writes down what it is told
class Told:
    def __init__(self):
        self.done, self.bad, self.noted = [], 0, []

    def la_open(self, node, error):
        self.done.append("open " + Path(node.decode()).parent.name)
        return 1

    def la_info(self, handle, info):
        info[:] = [1, 70_000, 55_000, 1000, 1, 33_000]

    def la_lamp(self, handle, i, lamp):
        lamp[:] = [3000, 8000, 0, 1, 4000, 0, 1]

    def la_frame(self, *_):
        self.noted.append(noted())
        self.done.append("frame")
        return 0

    def la_release(self, _):
        self.done.append("release")
        return self.bad

    def la_close(self, _):
        self.done.append("close")


def noted():
    return sorted(json.loads(path.read_text())["taken"]) if (path := Path(os.environ["XDG_CONFIG_HOME"]) / "v4-lighting/lamps.json").exists() else []


def on(bus, name, vendor, product):
    folder = plug(REAL, name, f"0000{vendor}", f"0000{product}", "Maker Pad")
    text = (folder / "device/uevent").read_text()
    (folder / "device/uevent").write_text(text.replace("HID_ID=0003", f"HID_ID={bus}"))


def look(**options):
    told.done.clear()
    why = {}
    try:
        found = lamparray.find(set(), {**options, "why": why})
    except base.NotReady:
        found = []
    return found, {id: str(reason) for id, reason in why.items()}


def crash():
    """As if the service was killed: nothing is closed, and the next one knows nothing."""
    lamparray._open.clear(), lamparray._later.clear(), told.done.clear()


subprocess.run(["rm", "-rf", *ROOT.glob("hidraw*")], check=True)
real_load, told = lamparray.load, Told()
lamparray.load = lambda: told
back = getattr(lamparray, "give_back", lambda: None)
for name, bus, vendor, product in ("hidraw1", "0003", "239A", "80CE"), ("hidraw2", "0005", "239A", "0001"), ("hidraw3", "0018", "239A", "0002"):
    on(bus, name, vendor, product)
found, why = look()
ids = [light.device.id for light in found]
[light.release() for light in found]
found, why_on = look(untried=["239a:0001", "239a:0002"])
ids_on = sorted(light.device.id for light in found)
reasons = [str(light.refused()) for light in found]
[light.release() for light in found]
catalog_says = {}
for port in "1-8", "Bluetooth", "Built in":
    c = catalog.describe("239a:80ce", port, "Maker Pad", functions=(families()["lamparray"]["function"],))
    catalog_says[port] = catalog.untried(c)
check("asked", ids == ["239a:80ce"] and sorted(why) == ["239a:0001", "239a:0002"] and all("nobody has tried" in reason for reason in why.values())
      and ids_on == ["239a:0001", "239a:0002", "239a:80ce"] and not why_on and catalog_says == {"1-8": False, "Bluetooth": True, "Built in": True},
      f"opened {ids}, why {why}, switched on {ids_on}, offered {catalog_says}")

subprocess.run(["rm", "-rf", *ROOT.glob("hidraw*")], check=True)
on("0003", "hidraw1", "048D", "C193"), on("0003", "hidraw2", "048D", "C195")
found, why = look(untried=["048d:c193", "048d:c195"])
check("left", not found and not told.done and sorted(why) == ["048d:c193", "048d:c195"], f"{told.done}, {why}")
lamparray._open.clear()

subprocess.run(["rm", "-rf", *ROOT.glob("hidraw*")], check=True)
on("0003", "hidraw1", "239A", "80CE")
(light,), _ = look()
before, told.noted = noted(), []
light.draw(bytes(3 * light.device.rows * light.device.columns)), light.draw(bytes(3 * light.device.rows * light.device.columns))
light.release()
after = noted()
(light,), _ = look()
light.draw(bytes(3 * light.device.rows * light.device.columns))
told.bad = -5
light.release()
told.bad = 0
check("noted", before == [] and told.noted == [["239a:80ce"]] * 3 and after == [] and noted() == ["239a:80ce"], f"before {before}, at the frames {told.noted}, after {after}, after an error {noted()}")

(light,), _ = look()
light.draw(bytes(3 * light.device.rows * light.device.columns))
told.done.clear()
back()
alone = [*told.done], noted()
crash(), back()
given = [*told.done], noted()
lamparray.find(set(), {})[0].draw(bytes(3 * 1))
crash()
told.bad = -5
back(), back()
failed = [*told.done], noted()
told.bad = 0
crash()
(ROOT / "hidraw1").rename(ROOT / "away")
back()
gone = [*told.done], noted()
(ROOT / "away").rename(ROOT / "hidraw1")
on("0005", "hidraw1", "239A", "80CE")  # and now it waits for the user
crash()
found, _ = look()
refused = found, [*told.done], noted()
FULL = ["open hidraw1", "release", "close"]
check("back", alone == ([], ["239a:80ce"]) and given == (FULL, []) and failed == (FULL, ["239a:80ce"]) and gone == ([], ["239a:80ce"]) and refused == ([], FULL, []),
      f"lit {alone}, after a crash {given}, failed twice {failed}, not there {gone}, not to be lit {refused}")
crash()
on("0003", "hidraw1", "239A", "80CE")
(light,), _ = look()
light.draw(bytes(3)), crash()
from v4.service import loop  # noqa: E402
real_step, loop.Service.step = loop.Service.step, lambda self: (time.sleep(.5), loop.ipc.send("quit"))[0] or .01
loop.Hub, loop.inputs = None, types.SimpleNamespace(idle_reader=lambda: None, before_display_ends=lambda _: None)  # no light, and no display


def no_engine():
    raise loop.EngineError("not here")


loop.Player = no_engine
loop.settings.FOLDER = ROOT / "app"  # never the settings of whoever runs this check
loop.settings.FOLDER.mkdir()
loop.Store.__init__.__defaults__ = (loop.settings.FOLDER,)
loop.Service().run()
loop.Service.step = real_step
check("start", told.done == FULL and noted() == [], f"the service started, with no light on: {told.done}")
subprocess.run(["rm", "-rf", *ROOT.glob("hidraw*")], check=True)
crash()
lamparray.load = real_load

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
    check("trouble", getattr(no_access, "fix", 0) == "access" and isinstance(mute, base.NotReady) and then is mute and isinstance(gone, OSError)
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
