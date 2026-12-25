#!/usr/bin/env python3
"""Check the Razer models that nobody here has tried, from the list to the bytes, against simulated devices.

    OPENRAZER_SRC=/path/to/openrazer [OPENRGB_SRC=/path/to/OpenRGB] /usr/bin/python3 tests/razer_check.py [part ...]

Needs a C compiler. No real device is opened: the driver only sees folders in a temporary directory, and
tests/support/fake_hidraw.c answers for them. With names of parts, such as "smoke", it runs only those. Without a source, what needs it is not run,
and the last line says so.

Pass criteria, written before the first run:
 smoke     one model for each kind of frame, hand-back and checksum in the list goes through find(), draw() and release(). Every
           report is, in all 90 bytes, what OpenRazer's own C code makes for the same colors. Its first reports are printed.
 known     1532:0287 and 1532:0c02: every call of the driver, 83 and 22 reports, with the SHA-256 that native/v4hid.c gave at commit
           c538e17, before any other model was in it.
 same      for EVERY model of the list, with another color in each light: version, frame and hand-back are OpenRazer's reports, byte
           for byte and in the same order. A hand-back that OpenRazer's service repeats, the same for each light, goes out once. The
           interface and the pause are OpenRazer's too. Only models with a second source may have interface 2 where OpenRazer has 1.
           The DeathAdder V2 (0084) alone is handed back with a soft white frame and no effect: one like Static or Off makes it stop until it is
           unplugged, as at least five owners found (OpenRGB issues 2890, 3496 and 3596).
 battery   the list says of exactly those models that they have one of which OpenRazer reads the charge.
 still     a picture that stands still for 2.5 s goes to a model with a battery once, and to one without 3 or 4 times, as Fn keys may change
           it. A new picture is sent at once to both.
 pauses    a model that says "busy", or that its wireless part does not answer, gets at most 6 frames in 3 s and not 90, and the window says so.
           Once it answers again, the newest picture is there within 6 s.
 openrgb   for those, OpenRGB's own C++ code makes the same frame, byte for byte (its version of the storage byte included).
 lists     makers/razer.json, the table in v4hid.c, and the rule that setup-root.sh writes have the same models and interfaces.
           make_razer.py would write nothing new. openrgb-devices.txt has the 92 models that it had before this driver, as OpenRGB
           may light them until the user switches ours on, and neither of the two tested ones.
 ways      the product list names the own driver first for each of them, and OpenRazer for each model that make_razer.py leaves out.
 off       with all of them switched on, the OpenRGB that this app starts gets a settings file with OpenRGB's names for them switched
           off, for each model that its source lists, and those of products/shared.json. No name of a model that was left out is in it,
           and the user's own choices stay. Of the QMK keyboards that the user taught OpenRGB those are gone that were switched on here,
           and the numbers of shared.json.
 gate      tests/native/razer_check.c, with the address and undefined behaviour sanitizers: see there. Each of its broken drivers fails.
 shapes    every model has the same lights in the same places as backends/openrazer.py would give it, and says that they are
           assumed and that nobody tried it.
 hub       one model for each kind of frame in a real Hub, together with the BlackWidow V4: all are lit with their own colors,
           and handed back at the end with OpenRazer's reports.
 unplugged in the middle of a frame: the hub drops that one within 3 s, the others go on, and it is lit again after it came back.
 busy      a device that is always busy, one that answers for a mouse that is not there, and one that says no: none is lit, no
           color is sent to it, find() takes less than 1 s, and the V4 is lit all the same.
 slow      while a wireless mouse with 59.9 ms pauses is drawn, the V4 gets at least 20 frames per second.
 keys      a made-up description with keys, in each way to write it: that interface is not opened or named, for models with interface 0,
           2 and 3; the test in the rule, run by sh as udev does, says the same. A mouse without keys passes both. The V4 is found
           without its description being asked for.
 openrazer a model that OpenRazer's kernel driver holds is left to it, and so is no reason to ask for access. The V4 is not.
 untried   nothing is sent to a model, not even a question, before its id is in "untried" of the options, and nobody is asked for access to it.
           The OpenRGB that this app started has it until then, but never looks for the numbers of products/shared.json. After the switch that OpenRGB starts again without it, our driver
           lights it within 15 s, and at no moment both do. Taking the switch back hands the light back with OpenRazer's reports, nothing
           more is sent, and OpenRGB gets it again. An OpenRGB that this app did not start keeps running: ours sends nothing and
           says why, and lights it once that one has ended. The V4 is lit all the time. Options that make no sense switch nothing on.
 broken    the same with five mistakes made on purpose, each of which must be noticed: no question, ours does not ask for an OpenRGB,
           the OpenRGB is not started again, and OpenRGB is not told the names, or not those of shared.json.
 late      a model is lit, and then an OpenRGB starts that this app did not start: within 6 s the light is handed back with OpenRazer's
           reports, nothing more is sent, and the reason is there. The V4 is lit all the time. When that OpenRGB ends, it is lit again. This
           is asked on another thread than the one that draws. With all processes of this computer it takes less than 50 ms of the processor.
 running   made-up folders like those in /proc. An OpenRGB is known by its name, by its program (that of 0.9, unpacked, has the name
           "AppRun.wrapped"), and if it belongs to another user by the folder that its AppImage made. An editor or Python with OpenRGB's
           name in its arguments, another program's "AppRun.wrapped", our own server and one that has ended are not taken for one.
 older     an OpenRGB of the user is asked for its version. 0.6, 0.61, 0.7, 0.71, and one that says nothing or does not end, are not
           started, and the message says why. 0.8, 0.81, 0.9, 1.0rc2, 1.0 and 1.1 are. A 0.7 on another computer does not say USB
           numbers: what it calls 258a:0016 and 258a:0049 (its SinowealthControllerDetect.cpp, lines 225 to 232, read by hand) gets
           nothing. Since 1.0 the first of these names is that of 258a:010c, which is no danger: it stays switched on, and may be lit.
 settings  one QMK keyboard in the user's OpenRGB.json is written wrong, in 7 ways: everything else in the file stays, also the
           other keyboards. If the file can't be read, OpenRGB is not started, as it would switch on what the user has switched off.
 nameless  the ten models that OpenRGB a4d6ce27 doesn't know. An OpenRGB that this app did not start may know them: they wait. One that
           this app started and that has such a device starts again without the name that it says, once, and never gets colors for it.
 twins     two of one model: both are lit, each with its own colors. When the first goes, the second keeps its number, and is not opened twice.
 beside    the V4 together with every device of other makers in setup-root.sh, among them the light bar of a laptop: the V4 is found, and
           nothing is sent to the others.
 refuses   a model says no to a frame: it is not called "Lit", without a report more. When it takes them again, it is.
 access    no permission for a new model: the V4 is lit, and the next look asks for the job "access". With permission nobody is asked.
"""
import ctypes
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SOURCE, RGB = (Path(os.environ[name]).resolve() if os.environ.get(name) else None for name in ("OPENRAZER_SRC", "OPENRGB_SRC"))
if "V4_HIDRAW" not in os.environ:  # start again with the simulated devices
    with tempfile.TemporaryDirectory(prefix="v4r") as folder:
        fake = Path(folder) / "fake.so"
        subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Werror", "-o", fake, HERE / "tests/support/fake_hidraw.c", "-ldl"], check=True)
        for name in ("run", "cache", "hidraw", "work"):
            (Path(folder) / name).mkdir(mode=0o700)
        sys.exit(subprocess.run([sys.executable, "-B", __file__, *sys.argv[1:]], timeout=300, env={
            **os.environ, "LD_PRELOAD": str(fake), "V4_HIDRAW": folder + "/hidraw", "XDG_RUNTIME_DIR": folder + "/run",
            "XDG_CACHE_HOME": folder + "/cache", "XDG_CONFIG_HOME": folder + "/config"}).returncode)

sys.path[:0] = [str(HERE), str(HERE / "tests/support")]
from openrazer_reports import reports as theirs  # noqa: E402

from v4.devices import catalog, hub, shapes, untried  # noqa: E402
from v4.devices.backends import openrazer, razer  # noqa: E402
from v4.devices.backends import openrgb as openrgb_  # noqa: E402
from v4.devices.base import WRITTEN, NotReady  # noqa: E402
from v4.system import openrgb as server  # noqa: E402
from v4.system import setup  # noqa: E402

ROOT, WORK = Path(os.environ["V4_HIDRAW"]), Path(os.environ["V4_HIDRAW"]).parent / "work"
MODELS = {int(product["id"][5:], 16): product for product in razer.UNTRIED.values()}
MOUSE = bytes.fromhex("05010902a1010901a100050919012905150025017501950581029501750381010501093009311581257f7508950281060938950181 06c0c0")  # wheel, buttons
V4 = 0x0287
IDS = [product["id"] for product in MODELS.values()]
ON, OPTIONS = {"untried": IDS}, {"untried": {"on": IDS}}  # what a backend gets, and what the user has set


class Running:
    """/proc with only what this check itself started: not the OpenRGB of whoever runs it, nor that of another check at the same time."""
    @staticmethod
    def glob(pattern):
        def mine(path):
            try:
                return (path / "stat").read_text(errors="replace").rpartition(")")[2].split()[1] == str(os.getpid())
            except OSError:
                return False
        return [path for path in Path("/proc").glob(pattern) if mine(path)]


failed, skipped, asked = [], [], {}
server.PROC = Running


def check(name, passed, detail=""):
    print("PASS " if passed else "FAIL ", f"{name:<10}", detail, flush=True)
    if not passed:
        failed.append(name)


def colors(rows, columns, step=1):
    """Another color for each light."""
    return b"".join(bytes(((i * step + 1) % 256, 255 - i, (i * 37 + step) % 256)) for i in range(rows * columns))


def plug(product, interface=None, descriptor=MOUSE, driver="hid-generic", number=None):
    """A simulated device. Returns its folder."""
    if interface is None:
        interface = 3 if product == V4 else MODELS[product]["protocol"]["interface"]
    folder, place = ROOT / f"hidraw{number or product}", f"usb-0000:00:14.0-{product}/input{interface}"
    (folder / "device").mkdir(parents=True)
    (folder / "device/uevent").write_text(f"HID_ID=0003:00001532:0000{product:04X}\nHID_PHYS={place}\n")
    if descriptor is not None:
        (folder / "device/report_descriptor").write_bytes(descriptor)
    (folder / "device/driver").symlink_to(f"/sys/bus/hid/drivers/{driver}")
    (folder / "identity").write_text(f"1532 {product:04x} {place}")
    (folder / "node").touch(), (folder / "sent").touch()
    return folder


def unplug():
    for folder in ROOT.iterdir():
        shutil.rmtree(folder)


def sent(folder):
    data = (folder / "sent").read_bytes()
    return [data[i:i + 90] for i in range(0, len(data), 90)]


def wanted(products, step=1):
    """{product: OpenRazer's reports}. The ways to hand back are read from OpenRazer's service, as its client sees them."""
    from make_catalog import hardware
    methods = {attribute("USB_PID"): attribute("METHODS") for *_, attribute in hardware(SOURCE)}
    zones = {"scroll_wheel": "scroll"}
    ways = {product: [""] if "set_spectrum_effect" in methods[product] else
            [zones.get(zone, zone) for zone in openrazer.ZONES if f"set_{zones.get(zone, zone)}_spectrum" in methods[product]] for product in products}
    size = {product: (MODELS[product]["protocol"]["rows"], MODELS[product]["protocol"]["columns"]) for product in products}
    found = theirs(SOURCE, WORK, {product: (*size[product], colors(*size[product], step), ways[product]) for product in products})
    for product in found.keys() & {0x0084}:  # its version, a frame, and then no effect but a soft white frame
        rows = size[product][0]
        soft = theirs(SOURCE, WORK, {product: (*size[product], bytes([32]) * (rows * size[product][1] * 3), [])})[product]
        found[product] = found[product][:rows + 2] + soft[1:]
    return found


def without_twins(reports):
    """OpenRazer sends one standard effect for each of several lights, all the same. We send it once."""
    return [report for i, report in enumerate(reports) if report not in reports[max(i - 1, 0):i]]


def drawn(product):
    """What the backend sends to one model for one frame."""
    folder = plug(product)
    lights = razer.find(set(), ON)
    if len(lights) != 1:
        return []
    light, = lights
    light.draw(colors(light.device.rows, light.device.columns))
    light.release()
    return sent(folder)


def kinds():
    """One model for each kind: {(frame, back, checksum): product}"""
    found = {}
    for number, product in MODELS.items():
        found.setdefault(tuple(product["protocol"][key] for key in ("frame", "back", "checksum")), number)
    return found


def difference(ours, right):
    """Where two lists of reports are not the same, or "". The version is asked twice: by the driver, and for facts()."""
    right = [right[0], *right]
    for i, (a, b) in enumerate(zip(ours, right)):
        if a != b:
            at = [k for k in range(90) if a[k] != b[k]]
            return f"report {i}, bytes {at[:6]}: {[a[k] for k in at[:6]]}, not {[b[k] for k in at[:6]]}"
    return "" if len(ours) == len(right) else f"{len(ours)} reports, not {len(right)}"


def smoke():
    wrong, chosen = {}, kinds()
    right = wanted(chosen.values())
    for kind, product in chosen.items():
        unplug()
        ours = drawn(product)
        problem = difference(ours, without_twins([report for *_, report in right[product]]))
        wrong.update({product: problem} if problem else {})
        print(f"       {product:04x} {MODELS[product]['name']}: {kind}, {len(ours)} reports")
        for report in ours[1:3] + ours[-2:]:
            print("        ", report[:20].hex(" "), "...", report[86:].hex(" "))
    check("smoke", not wrong and len(chosen) >= 6, f"{len(chosen)} kinds, {len(wrong)} wrong {wrong}")


KNOWN = {0x0287: (83, "f4d2e4f19590cd69ba891ce0418fcc79a9f6b3c2443e016be2170bb93beada9c"), 0x0C02: (22, "68b2b416c6d3f95aa3c64c478b37b91e218502e455c9e404f173cb05d9c90356")}


def known():
    c, found = razer.load(), {}
    c.v4_frame.restype = ctypes.c_int
    for product, interface, size in ((V4, 3, 8 * 23 * 3), (0x0C02, 0, 3)):
        unplug()
        folder, error = plug(product, interface), ctypes.c_int()
        d = c.v4_open(str(folder / "node").encode(), ctypes.byref(error))
        c.v4_version(d), c.v4_layout(d), c.v4_serial(d, ctypes.create_string_buffer(23)), c.v4_status(d)
        frame = bytes((i * 7 + 1) % 256 for i in range(size))
        for picture in (frame, frame, frame[:-1] + b"\0", bytes(size)):
            c.v4_frame(d, picture, size)
        for name in range(12):
            for option in range(5):
                time.sleep(.055)
                c.v4_effect(ctypes.c_void_p(d), name, option, 0x123456, 0x789ABC, 0)
        for name, value in (("brightness", 77), ("game_mode", 1), ("macro_light", 1), ("macro_blink", 1), ("polling_rate", 500)):
            get, set_ = getattr(c, f"v4_{name}"), getattr(c, f"v4_set_{name}")
            get(ctypes.c_void_p(d)), set_(ctypes.c_void_p(d), value, 0), get(ctypes.c_void_p(d))
        c.v4_release(d), c.v4_close(d)
        found[product] = len(sent(folder)), hashlib.sha256((folder / "sent").read_bytes()).hexdigest()
    check("known", found == KNOWN, str({f"{product:04x}": (count, digest[:12]) for product, (count, digest) in found.items()}))


def same():
    right, wrong, twos = wanted(MODELS), {}, []
    asked.update(right)
    for product, entry in MODELS.items():
        unplug()
        protocol, places, pauses = entry["protocol"], {index for index, *_ in right[product]}, {pause for _, pause, _ in right[product]}
        problem = difference(drawn(product), without_twins([report for *_, report in right[product]]))
        two = places == {1} and protocol["interface"] == 2 and any("OpenRGB" in source for source in entry["sources"])
        twos += [f"{product:04x}"] * two
        if problem or not (places == {protocol["interface"]} or two) or pauses != {protocol["pause"]}:
            wrong[f"{product:04x}"] = problem or (places, pauses)
    check("same", not wrong, f"{len(MODELS) - len(wrong)} of {len(MODELS)} models identical, {sum(map(len, right.values()))} reports; over interface 2 instead of 1: {' '.join(twos)} {wrong or ''}")


def openrgb():
    """OpenRGB's RazerController.cpp with stand-ins for its libraries: SetLEDs() of the models that have two sources."""
    chosen = {number: product["protocol"] for number, product in MODELS.items() if any("OpenRGB" in source for source in product["sources"])}
    folder = RGB / "Controllers/RazerController"
    stand = WORK / "openrgb"
    stand.mkdir()
    (stand / "hidapi.h").write_text("#pragma once\n#include <cstddef>\nstruct hid_device;\nextern \"C\" int hid_send_feature_report(hid_device *, const unsigned char *, size_t);\n"
                                    "extern \"C\" int hid_get_feature_report(hid_device *, unsigned char *, size_t);\nextern \"C\" void hid_close(hid_device *);\n")
    (stand / "RGBController.h").write_text("#pragma once\n#include <string>\n#include <vector>\ntypedef unsigned RGBColor;\n#define RGBGetRValue(c) ((c) & 255)\n#define RGBGetGValue(c) ((c) >> 8 & 255)\n"
                                           "#define RGBGetBValue(c) ((c) >> 16 & 255)\ntypedef int device_type;\nstruct keyboard_keymap_overlay_values;\n"
                                           + "enum { " + ", ".join(sorted(set(re.findall(r"DEVICE_TYPE_\w+", (folder / "RazerDevices.cpp").read_text())))) + " };\n")
    (stand / "DeviceGuardManager.h").write_text("#pragma once\nstruct DeviceGuard {}; struct DeviceGuardLock {}; struct DeviceGuardManager { DeviceGuardManager(DeviceGuard *) {} DeviceGuardLock AwaitExclusiveAccess() { return {}; } };\n")
    (stand / "RazerDeviceGuard.h").write_text("#pragma once\n#include \"DeviceGuardManager.h\"\nstruct RazerDeviceGuard : DeviceGuard {};\n")
    (stand / "LogManager.h").write_text("#pragma once\n#define LOG_DEBUG(...)\n#define LOG_TRACE(...)\n#define LOG_INFO(...)\n#define LOG_WARNING(...)\n#define LOG_ERROR(...)\n")
    header, table = (folder / "RazerDevices.h").read_text(), (folder / "RazerDevices.cpp").read_text()
    pids = dict((int(value, 16), name) for name, value in re.findall(r"#define\s+(RAZER_\w+_PID)\s+(0x\w+)", header))
    rows = [re.search(rf'\{{\n    "[^"]*",\n    {pids[number]},\n(    \w+,\n){{6}}', table)[0] for number in chosen]
    (stand / "RazerDevices.h").write_text(re.sub(r"extern .*?;", "", re.sub(r'#include "(?!RGBController\.h).*', "", header)) + "\nextern const razer_device *device_list[]; extern const unsigned RAZER_NUM_DEVICES;\n")
    for name in ("RazerController.cpp", "RazerController.h"):
        (stand / name).write_text((folder / "RazerController" / name).read_text())  # beside the stand-ins, so that those are found first
    lines = "".join(f"static const razer_device d{i} = {row}}};\n" for i, row in enumerate(rows))
    (stand / "main.cpp").write_text(f'''#include "RazerController.h"
#include "RazerDevices.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
{lines}
const razer_device *device_list[] = {{{", ".join(f"&d{i}" for i in range(len(rows)))}}};
const unsigned RAZER_NUM_DEVICES = {len(rows)};
static int on;
extern "C" int hid_send_feature_report(hid_device *, const unsigned char *data, size_t size)
{{ if (on) {{ for (size_t i = 1; i < size; i++) printf("%02x", data[i]); puts(""); }} return (int)size; }}
extern "C" int hid_get_feature_report(hid_device *, unsigned char *data, size_t size) {{ memset(data, 0, size); return (int)size; }}
extern "C" void hid_close(hid_device *) {{}}
int main(int, char **argv)
{{
    std::vector<RGBColor> colors;
    for (char *c = argv[2]; *c; c += 6) {{ unsigned r, g, b; sscanf(c, "%2x%2x%2x", &r, &g, &b); colors.push_back(r | g << 8 | b << 16); }}
    RazerController *device = new RazerController(nullptr, nullptr, "", (unsigned short)strtol(argv[1], nullptr, 16), "");
    on = 1;
    device->SetLEDs(colors.data());
    fflush(stdout);
    _Exit(0);
}}
''')
    built = subprocess.run(["g++", "-std=c++17", "-w", "-I", stand, "-o", stand / "run", stand / "main.cpp", stand / "RazerController.cpp", "-pthread"], capture_output=True, text=True)
    wrong = {}
    for number, protocol in chosen.items() if not built.returncode else ():
        size = protocol["rows"], protocol["columns"]
        run = subprocess.run([stand / "run", f"{number:x}", colors(*size).hex()], capture_output=True, text=True, timeout=60)
        theirs_ = [bytes.fromhex(line) for line in run.stdout.split()]
        if theirs_ != [report for *_, report in asked[number]][1:size[0] + 2]:
            wrong[f"{number:04x}"] = len(theirs_), run.stderr[-200:]
    check("openrgb", not built.returncode and chosen and not wrong, f"{len(chosen)} models, {len(wrong)} wrong {wrong or ''}{built.stderr[:900]}")


def rule():
    """The udev rule for "access", written by the functions of setup-root.sh into a file here, without root."""
    text = (HERE / "v4/system/setup-root.sh").read_text()
    script = WORK / "setup-root.sh"
    script.write_text(text.replace("RULES=/etc/udev/rules.d/70-v4-lighting.rules", f"RULES={WORK}/rule").replace('main "$@"\n', "reload_rules() { :; }\nallow_access\n"))
    subprocess.run(["sh", script], check=True, env={**os.environ, "LD_PRELOAD": ""})
    return (WORK / "rule").read_text()


def lists():
    listed = {(number, product["protocol"]["interface"]) for number, product in MODELS.items()}
    source = (HERE / "v4/native/v4hid.c").read_text()
    table = source[source.index("MODELS[] = {"):]
    table = {(int(number, 16), int(interface)) for number, interface in re.findall(r"^    \{0x(\w{4}), (\d), ", table[:table.index("\n};")], re.M)}
    text = rule()
    ruled = {(int(product, 16), int(interface)) for vendor, product, interface, more in
             re.findall(r'idVendor}=="(\w+)", ATTRS{idProduct}=="(\w+)", ENV{V4_LIGHTS_0(\w)}="1"(.*)', text) if vendor == "1532" and more == ', ENV{V4_KEYS}="ask"'}
    old = {(int(product, 16), int(interface)) for vendor, product, interface in re.findall(r'idVendor}=="(\w+)", ATTRS{idProduct}=="(\w+)", ENV{V4_LIGHTS_0(\w)}="1"$', text, re.M) if vendor == "1532"}
    rgb = {int(word, 16) for line in (HERE / "v4/system/openrgb-devices.txt").read_text().splitlines() if line.startswith("1532") for word in line.split()[1:]}
    tested = {(V4, 3), (0x0C02, 0)}
    steps = set(re.findall(r'^ENV{V4_KEYS}=="none", ENV{V4_LIGHTS_0(\w)}=="1", ATTRS{bInterfaceNumber}=="0\1", TAG\+="uaccess"$', text, re.M))
    check("lists", table == listed | tested and ruled == listed and old == tested | {(V4, 4)} and steps == {str(i) for _, i in listed} and len(rgb & set(MODELS)) == 92 and not rgb & {V4, 0x0C02} and listed,
          f"{len(listed)} models in the list, {len(table) - 2} in the driver, {len(ruled)} in the rule; {table ^ listed ^ tested or ''} {ruled ^ listed or ''}")
    if SOURCE and RGB:
        run = subprocess.run([sys.executable, "-B", HERE / "tests/support/make_razer.py", SOURCE, RGB, "--check"], capture_output=True, text=True)
        check("lists", run.returncode == 0, (run.stdout.strip().splitlines() or [run.stderr])[-1])
        left = re.findall(r"^left out (\S+)", run.stdout, re.M)
        wrong = [id for id in left if catalog.describe(id).way != catalog.OPENRAZER]
        wrong += [number for number in MODELS if catalog.describe(f"1532:{number:04x}").way != catalog.OWN_DRIVER]
        check("ways", left and not wrong, f"{len(left)} left out, {len(wrong)} wrong {wrong or ''}")
        off(left)
    else:
        skipped.append("make_razer.py --check")


SHARED = {name for entry in json.loads((HERE / "v4/devices/products/shared.json").read_text())["numbers"] for name in entry.get("openrgb", ())}


def off(left):
    """The names are read from OpenRGB's source line by line here, not with make_razer.py."""
    folder, names = RGB / "Controllers/RazerController", {}
    ids = {words[1]: int(words[2], 16) for words in map(str.split, (folder / "RazerDevices.h").read_text().splitlines()) if words[:1] == ["#define"] and words[1].endswith("_PID")}
    for line in (folder / "RazerControllerDetect.cpp").read_text().splitlines():
        if line.startswith("REGISTER_HID_DETECTOR"):
            names.setdefault(ids[next(word for word in re.split(r"[\s,]+", line) if word.endswith("_PID"))], set()).add(line.split('"')[1])
    theirs, given = Path(os.environ["XDG_CONFIG_HOME"]) / "OpenRGB/OpenRGB.json", []
    theirs.parent.mkdir(parents=True)
    theirs.write_text('{"Detectors": {"detectors": {"Another": false, "One more": true}}}')
    program, start, server.program, server.start = server.program, server.start, lambda: "a program", lambda *more: given.extend(more)
    try:
        openrgb_._start(False, untried.names(ON))
    except NotReady:
        pass
    server.program, server.start, server.DATA = program, start, WORK / "data"
    found = json.loads((server._settings("", given[2]) / "OpenRGB.json").read_text())["Detectors"]["detectors"]
    wanted = {name for number in MODELS for name in names.get(number, ())}
    others = {name for id in left for name in names.get(int(id[5:], 16), ())}
    check("off", wanted and others and found == {**dict.fromkeys(wanted | SHARED | set(server.OURS), False), "Another": False, "One more": True} and not others & set(found),
          f"{len(wanted)} names off, {sum(number not in names for number in MODELS)} models that OpenRGB doesn't know, {len(others)} names left on")
    kinds = "QMKVialRGBDevices", "QMKOpenRGBDevices"
    theirs.write_text(json.dumps({kind: {"devices": [{"name": pid, "usb_vid": vid, "usb_pid": pid} for vid, pid in (("0x3434", "0x0123"), ("258A", "1007"), ("feed", "1"))]} for kind in kinds}))
    found = json.loads((server._settings("", untried.names({"untried": ["3434:0123"]})) / "OpenRGB.json").read_text())
    check("off", all([one["name"] for one in found[kind]["devices"]] == ["1"] for kind in kinds) and found["Detectors"]["detectors"]["Keychron RGB QMK/ZMK Keyboard"] is False, "QMK keyboards")


def shapes_():
    wrong = []
    for product, entry in MODELS.items():
        unplug()
        plug(product)
        light, = razer.find(set(), ON)
        kind = next(kind for name, kind in openrazer.KINDS.items() if name == {"laptop": "keyboard", "mousepad": "mousemat"}.get(entry["kind"], entry["kind"])) \
            if entry["kind"] in ("laptop", "mousepad", "keyboard", "mouse", "headset", "keypad") else "other"
        expected = shapes.matrix(entry["id"], entry["name"], kind, entry["protocol"]["rows"], entry["protocol"]["columns"])
        if light.device != expected or light.map != "assumed" or light.proof != WRITTEN or not 1 < light.fps <= 30:
            wrong.append(f"{product:04x}")
        light.release()
    check("shapes", not wrong, f"{len(MODELS)} models {wrong or ''}")


def until(seconds, condition):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(.02)
    return False


def hub_():
    unplug()
    chosen = {}
    for (frame, *_), product in kinds().items():
        chosen.setdefault(frame, product)
    folders = {product: plug(product) for product in (V4, *chosen.values())}
    lit = hub.Hub(OPTIONS, {"razer": razer.find})
    ids = {f"1532:{product:04x}" for product in folders}
    found = until(5, lambda: {device.id for device in lit.devices} == ids)
    frames = lambda step: {device.id: colors(device.rows, device.columns, step) for device in lit.devices}  # noqa: E731
    right = {step: wanted(chosen.values(), step) for step in (1, 3, 5)}

    def shows(product, step):
        rows = MODELS[product]["protocol"]["rows"]
        return [report for *_, report in right[step][product]][1:rows + 2] == sent(folders[product])[-rows - 1:]
    lit.draw(frames(1))
    first = until(3, lambda: all(shows(product, 1) for product in chosen.values()))
    check("hub", found and first, f"{len(ids)} devices, {sorted(ids)}")

    away, *others = chosen.values()
    (folders[away] / "ends").write_text(str(len(sent(folders[away])) + 1))  # after the first report of the next frame
    lit.draw(frames(3))
    moved = until(3, lambda: all(shows(product, 3) for product in others))
    dropped = until(3, lambda: f"1532:{away:04x}" not in {device.id for device in lit.devices})
    before = len(sent(folders[V4]))
    lit.draw(frames(5))
    others_go_on = until(3, lambda: all(shows(product, 5) for product in others) and len(sent(folders[V4])) > before)
    shutil.rmtree(folders[away])
    folders[away] = plug(away)

    def again():
        lit.draw(frames(5))
        return f"1532:{away:04x}" in {device.id for device in lit.devices} and shows(away, 5)
    back = until(15, again)
    check("unplugged", moved and dropped and others_go_on and back, f"others drawn {moved}, dropped {dropped}, others go on {others_go_on}, back {back}")
    lit.close()
    handed = [product for product in chosen.values() if not _handed_back(product, folders[product], right[1][product])]
    check("hub", not handed, f"handed back, {len(handed)} wrong {handed or ''}")


def _handed_back(product, folder, right):
    tail = without_twins([report for *_, report in right])[MODELS[product]["protocol"]["rows"] + 2:]
    return tail and sent(folder)[-len(tail):] == tail


def busy():
    result = {}
    products = [next(number for number, product in MODELS.items() if product["protocol"]["pause"] == pause) for pause in (59900, 600, 31000)]
    for product in products:
        for state in ("busy", "asleep", "mute"):
            unplug()
            folder, keyboard = plug(product), plug(V4)
            (folder / state).touch()
            start = time.monotonic()
            lights = razer.find(set(), ON)
            took = time.monotonic() - start
            [light.release() for light in lights]
            try:
                razer.find({"1532:0287"}, ON)
                said = ""
            except NotReady as error:
                said = str(error)
            versions = all(report[6:8] == b"\0\x81" for report in sent(folder))
            result[f"{product:04x} {state}"] = [light.device.id for light in lights] == ["1532:0287"] and took < 1 and versions and MODELS[product]["name"] in said and len(sent(keyboard)) > 0, round(took, 2)
    check("busy", all(passed for passed, _ in result.values()), str(result))


def slow():
    unplug()
    product = next(number for number, entry in MODELS.items() if entry["protocol"]["pause"] == 59900)
    folders = plug(product), plug(V4)
    lit = hub.Hub(OPTIONS, {"razer": razer.find})
    until(5, lambda: len(lit.devices) == 2)
    start, step = time.monotonic(), 0
    while time.monotonic() - start < 3:
        step += 1
        lit.draw({device.id: colors(device.rows, device.columns, step) for device in lit.devices})
        time.sleep(1 / 30)
    seconds = time.monotonic() - start
    shown = [sum(report[6:8] == b"\x0f\x02" and report[10] == 8 for report in sent(folder)) / seconds for folder in folders]
    lit.close()
    check("slow", shown[1] >= 20 and shown[0] > 2, f"{shown[1]:.0f} frames per second on the V4, {shown[0]:.0f} on {MODELS[product]['name']}")


KEYS = {"a keyboard": "05010906a101050719e029e71500250175019508 8102c0", "a list of keys": "0501 0980 a101 0507 1900 29ff c0", "page in two bytes": "050c0901a101 060700 1900 29ff c0",
        "page in four bytes": "050c0901a101 0707000000 1900 29ff c0", "usages with their page": "050c0901a101 0be0000700 8102 c0", "after a mouse": MOUSE.hex() + "05010906a1010507c0"}


def keys():
    line = re.search(r"^ENV{V4_KEYS}==\"ask\", PROGRAM==\"/bin/sh -c '(.*)'\", ENV{V4_KEYS}=\"none\"$", rule(), re.M)[1]

    def udev(path):  # as udev reads it: %S is /sys, %p the path of the device in it, $$ one $
        return subprocess.run(["/bin/sh", "-c", line.replace("%S%p", str(path)).replace("$$", "$")], env={**os.environ, "LD_PRELOAD": ""}).returncode == 0
    wrong, tried = [], 0
    chosen = [next(number for number, product in MODELS.items() if product["protocol"]["interface"] == interface) for interface in (0, 2, 3)]
    for product in chosen:
        for name, text in {**KEYS, "nothing": "", "a mouse": MOUSE.hex(), "missing": None}.items():
            unplug()
            folder = plug(product, descriptor=None if text is None else bytes.fromhex(text))
            nodes, opens = setup.light_nodes(), udev(folder)
            lights = razer.find(set(), ON)
            good = name == "a mouse"
            if bool(nodes) != good or opens != good or bool(lights) != good or bool(sent(folder)) != good:
                wrong.append((f"{product:04x}", name, bool(nodes), opens, len(lights)))
            [light.release() for light in lights]
            tried += 1
    unplug()
    plug(V4, descriptor=None)
    check("keys", not wrong and "keyboard" in setup.light_nodes(), f"{tried} descriptions, {len(wrong)} wrong {wrong or ''}")


def held():
    unplug()
    result, product = [], next(iter(MODELS))
    for driver, ours in (("razermouse", False), ("razerkbd", False), ("razeraccessory", False), ("razerkraken", False), ("razer", True), ("hid-generic", True)):
        unplug()
        folder = plug(product, driver=driver)
        os.chmod(folder / "node", 0)
        result.append(bool(setup.light_nodes()) == ours and setup.done("access") == (not ours and setup.RULES.exists()))
    unplug()
    plug(V4, driver="razerkbd")
    check("openrazer", all(result) and "keyboard" in setup.light_nodes(), str(result))


def story(product):
    """(what, whether it came true, detail) of a model that is switched on and off again next to an OpenRGB."""
    id, names, runs = f"1532:{product:04x}", MODELS[product]["openrgb"], WORK / "runs"
    unplug()
    folder, _ = plug(product), plug(V4)
    runs.write_text("")
    with socket.create_server(("127.0.0.1", 0)) as free:
        server.PORT = free.getsockname()[1]
    os.environ.update(FAKE_DEVICE=str(folder), FAKE_NAMES=json.dumps(names), FAKE_RUNS=str(runs))
    fake = [sys.executable, "-B", str(HERE / "tests/support/fake_openrgb.py")]
    server.program = lambda: ("own copy", fake)
    backends, before = {"razer": razer.find, "openrgb": openrgb_.find}, {"openrgb": {"on": True}}
    after, step, lit, user = {**before, "untried": {"on": [id]}}, 0, None, None

    def shown(condition, seconds=15):
        """Draw all the time, as the service does, until this is true."""
        def once():
            nonlocal step
            step += 1
            lit.draw({device.id: colors(device.rows, device.columns, step) for device in lit.devices})
            return condition()
        return until(seconds, once)

    def ids():
        return {device.id for device in lit.devices}
    try:
        lit = hub.Hub(before, backends)
        had = shown(lambda: runs.read_text() == "on\n" and ids() == {"1532:0287"})
        shown(lambda: "razer" in lit.problems, 5)  # said at the second look, as the first one found the V4
        problem = str(lit.problems.get("razer"))
        yield "before", had and not sent(folder) and "nobody has tried it" in problem and ids() == {"1532:0287"}, f"{len(sent(folder))} reports, OpenRGB {runs.read_text().split()}, {problem!r}"
        os.chmod(folder / "node", 0)
        said = json.loads((server.DATA / "openrgb-settings/OpenRGB.json").read_text())["Detectors"]["detectors"]
        yield "shared", SHARED and {name for name in SHARED if said.get(name) is False} == SHARED, f"{len(SHARED)} names, {len(SHARED & set(said))} told"
        yield "access", "access" not in setup.missing() and not setup.done("access"), "not missing, but there to be allowed"
        os.chmod(folder / "node", 0o600)

        anew = not lit.adopt(after)
        lit.close()
        lit, start = hub.Hub(after, backends), time.monotonic()
        on = shown(lambda: ids() == {id, "1532:0287"} and len(sent(folder)) > 9 and runs.read_text() == "on\noff\n")
        took = time.monotonic() - start
        shown(lambda: False, 1)
        yield "on", anew and on and not (folder / "both").exists(), f"after {took:.1f} s {len(sent(folder))} reports, OpenRGB {runs.read_text().split()}, both {(folder / 'both').exists()}"

        anew = not lit.adopt(before)
        lit.close()
        many, back = len(sent(folder)), _handed_back(product, folder, wanted([product])[product])
        lit = hub.Hub(before, backends)
        off = shown(lambda: runs.read_text() == "on\noff\non\n")
        shown(lambda: False, 1)
        yield "off", anew and back and off and len(sent(folder)) == many and ids() == {"1532:0287"}, f"handed back {back}, then {len(sent(folder)) - many} reports, OpenRGB {runs.read_text().split()}"

        lit.close()
        server.stop()
        user = subprocess.Popen([*fake, "--server-port", str(server.PORT)], start_new_session=True)
        until(5, lambda: runs.read_text().count("on") == 3)
        lit = hub.Hub(after, backends)
        shown(lambda: "did not start" in str(lit.problems.get("razer")), 5)
        shown(lambda: False, 2)
        problem = str(lit.problems.get("razer"))
        quiet = len(sent(folder)) == many and user.poll() is None and "did not start" in problem and ids() == {"1532:0287"}
        user.kill()
        user.wait()
        yield "theirs", quiet and shown(lambda: ids() == {id, "1532:0287"}) and not (folder / "both").exists(), problem
    finally:
        if lit:
            lit.close()
        if user:
            user.kill()
        openrgb_._leave()


def untried_():
    for what, ok, detail in story(next(number for number, product in MODELS.items() if "openrgb" in product)):
        check("untried", ok, f"{what}: {detail}")
    odd = {"untried": "1532:0044"}, {"untried": {"on": "1532:0044"}}, {"untried": {"on": {"1532:0044": True}}}, {"untried": [IDS]}, {"untried": {"on": [7, None, ["1532:0044"]]}}, {}
    check("untried", not any(hub.chosen(options) for options in odd) and hub.chosen(OPTIONS) == sorted(IDS), f"{len(odd)} odd options")


def broken():
    product = next(number for number, product in MODELS.items() if "openrgb" in product)
    for what, module, name, instead in (("no question", untried, "refusal", lambda *_: None), ("does not look for an OpenRGB", server, "in_the_way", lambda names: ""),
                                        ("not started again", server, "left_out", lambda: None), ("names not told", untried, "names", lambda options: sorted(untried.left_alone())),
                                        ("shared.json not told", untried, "left_alone", dict)):
        right = getattr(module, name)
        setattr(module, name, instead)
        try:
            noticed = next((f"{step}: {detail}" for step, ok, detail in story(product) if not ok), None)
        finally:
            setattr(module, name, right)
        check("broken", noticed, f"{what} -> {noticed}")


def theirs_starts(fake):
    """An OpenRGB that this app did not start."""
    return subprocess.Popen([*fake, "--server-port", str(server.PORT)], start_new_session=True)


def late():
    product = next(number for number, product in MODELS.items() if "openrgb" in product)
    id, runs = f"1532:{product:04x}", WORK / "runs"
    unplug()
    folder, _ = plug(product), plug(V4)
    runs.write_text("")
    with socket.create_server(("127.0.0.1", 0)) as free:
        server.PORT = free.getsockname()[1]
    os.environ.update(FAKE_DEVICE=str(folder), FAKE_NAMES=json.dumps(MODELS[product]["openrgb"]), FAKE_RUNS=str(runs))
    lit, user, step, asked_by, refusal = hub.Hub({"untried": {"on": [id]}}, {"razer": razer.find}), None, 0, [], untried.refusal

    def shown(condition, seconds):
        def once():
            nonlocal step
            step += 1
            lit.draw({device.id: colors(device.rows, device.columns, step) for device in lit.devices})
            return condition()
        return until(seconds, once)

    def ids():
        return {device.id for device in lit.devices}

    def asks(*what):
        asked_by.append(threading.current_thread().name)
        return refusal(*what)
    untried.refusal = asks
    try:
        on = shown(lambda: ids() == {id, "1532:0287"} and len(sent(folder)) > 9, 10)
        user, start = theirs_starts([sys.executable, "-B", str(HERE / "tests/support/fake_openrgb.py")]), time.monotonic()
        back = shown(lambda: ids() == {"1532:0287"}, 12)
        took, many, handed = time.monotonic() - start, len(sent(folder)), _handed_back(product, folder, wanted([product])[product])
        shown(lambda: "did not start" in str(lit.problems.get("razer")), 5)
        shown(lambda: False, 1)
        check("late", on and back and took < 6 and handed and len(sent(folder)) == many and "did not start" in str(lit.problems.get("razer")) and ids() == {"1532:0287"},
              f"lit {on}, given back {back} after {took:.1f} s, by its reports {handed}, then {len(sent(folder)) - many} more; {lit.problems.get('razer')}")
        user.kill()
        user.wait()
        check("late", shown(lambda: ids() == {id, "1532:0287"} and len(sent(folder)) > many, 10), "lit again when it has ended")
        times, server.PROC = [], Path("/proc")
        for _ in range(21):
            start = time.thread_time()
            server._of_others()
            times.append(time.thread_time() - start)
        server.PROC, many = Running, len(list(Path("/proc").glob("[0-9]*")))
        check("late", set(asked_by) == {"find razer"} and sorted(times)[10] < .05, f"asked {len(asked_by)} times by {set(asked_by)}, {1000 * sorted(times)[10]:.1f} ms for {many} processes")
    finally:
        untried.refusal = refusal
        lit.close()
        if user:
            user.kill()


def running():
    folder, before, ours = WORK / "proc", server.PROC, server.ours
    unpacked, mounted = "/home/x/squashfs-root", "/tmp/.mount_OpenRGabcdef"
    rows = [  # name, program (None: of another user), arguments, state, session, whether it is one
        ("openrgb", "/usr/bin/openrgb", "openrgb", "S", 5, True), ("OpenRGB_0.9_x86", "/home/x/OpenRGB_0.9_x86_64.AppImage", "./OpenRGB_0.9_x86_64.AppImage", "S", 5, True),
        ("AppRun.wrapped", f"{unpacked}/usr/bin/OpenRGB", f"{unpacked}/AppRun.wrapped", "S", 5, True), ("AppRun.wrapped", "/tmp/x/usr/bin/OpenRGB (deleted)", "./AppRun.wrapped", "S", 5, True),
        ("openrgb", None, "/usr/bin/openrgb", "S", 5, True), ("AppRun.wrapped", None, f"{mounted}/AppRun.wrapped --server", "S", 5, True), ("openrgb", "/usr/bin/openrgb", "openrgb", "Z", 5, False),
        ("AppRun.wrapped", f"{unpacked}/usr/bin/OpenRGB", f"{unpacked}/AppRun.wrapped", "S", 77, False), ("AppRun.wrapped", "/home/x/squashfs-root/usr/bin/krita", "/home/x/squashfs-root/AppRun.wrapped openrgb", "S", 5, False),
        ("AppRun.wrapped", None, "/tmp/.mount_Krita12/AppRun.wrapped OpenRGB", "S", 5, False), ("vim", "/usr/bin/vim", "vim OpenRGB.cpp", "S", 5, False), ("python3", "/usr/bin/python3.10", "python3 tests/openrgb_check.py", "S", 5, False),
        ("less", None, "less /home/x/OpenRGB/openrgb.log", "S", 5, False), ("kworker/0:1", None, "", "I", 0, False)]
    wrong, server.PROC, server.ours = [], folder, lambda: 77
    try:
        for name, program, arguments, state, session, is_one in rows:
            shutil.rmtree(folder, ignore_errors=True)
            (folder / "4242").mkdir(parents=True)
            (folder / "4242/stat").write_text(f"4242 ({name}) {state} 1 4242 {session} 0")
            (folder / "4242/comm").write_text(name + "\n")
            (folder / "4242/cmdline").write_bytes(b"".join(word.encode() + b"\0" for word in arguments.split()))
            if program:
                (folder / "4242/exe").symlink_to(program)
            if server._of_others() != is_one:
                wrong.append((name, program, arguments, state))
    finally:
        server.PROC, server.ours = before, ours
    check("running", not wrong, f"{len(rows)} programs, wrong: {wrong}")


def older():
    said, program, answers = WORK / "said", server.program, {}
    command = WORK / "an-openrgb"
    command.write_text(f"""#!/bin/sh
case "$*" in --version) cat {said}; [ -s {said} ] || sleep 60;; *) echo "$*" >> {WORK}/started; exec sleep 60;; esac
""")
    command.chmod(0o755)
    server.program, patience = lambda: ("installed", [str(command)]), getattr(server, "PATIENCE", None)
    server.PATIENCE = 1
    try:
        for version in ("0.6", "0.61", "0.7", "0.71", "", "strange", "0.8", "0.81", "0.9", "1.0rc2", "1.0", "1.1"):
            said.write_text(f"OpenRGB {version}, for controlling RGB lighting.\n  Version:\t\t {version}\n" if version else "")
            os.utime(command, (len(answers), len(answers)))  # another program each time
            (WORK / "started").unlink(missing_ok=True)
            problem = server.start(True, None)
            until(3, lambda: problem or (WORK / "started").exists())
            answers[version] = (WORK / "started").exists(), problem
            server.stop()
    finally:
        server.program, server.PATIENCE = program, patience
    right = {version: (answer[0], bool(answer[1])) for version, answer in answers.items()}
    check("older", right == {**dict.fromkeys(("0.6", "0.61", "0.7", "0.71", "", "strange"), (False, True)), **dict.fromkeys(("0.8", "0.81", "0.9", "1.0rc2", "1.0", "1.1"), (True, False))}
          and "0.71" in str(answers["0.71"][1]) and "0.8" in str(answers["0.71"][1]), f"{answers}")
    names = {name: catalog.dangers()[id] for name, id in (("FL ESPORTS F11", "258a:0049"), ("Sinowealth Keyboard", "258a:0016"))}
    far = {name: openrgb_.danger(types.SimpleNamespace(name=name, usb="", location="HID: 1-1"), False) for name in names}
    near = openrgb_.danger(types.SimpleNamespace(name="Sinowealth Keyboard", usb="258a:010c", location="HID: 1-1"), True)
    check("older", far == names and near == "" and "Sinowealth Keyboard" not in untried.names({}), f"0.7 on another computer: {far}; 258a:010c here: {near!r}")


def settings():
    theirs, data = Path(os.environ["XDG_CONFIG_HOME"]) / "OpenRGB/OpenRGB.json", server.DATA
    theirs.parent.mkdir(parents=True, exist_ok=True)
    server.DATA, wrong, good = WORK / "data", [], {"name": "Mine", "usb_vid": "0xFEED", "usb_pid": "0x0001"}
    rest = {"Theme": {"theme": "dark"}, "Detectors": {"detectors": {"Another": False, "One more": True}, "initial_detection_delay_ms": 5}}
    strange = {"name": "x", "usb_vid": "0x3434"}, {**good, "usb_pid": "zz"}, {**good, "usb_pid": None}, {**good, "usb_pid": 7}, "text", None, ["0xFEED", "0x0001"]
    for bad in strange:
        for kind in "QMKVialRGBDevices", "QMKOpenRGBDevices":
            theirs.write_text(json.dumps({**rest, kind: {"devices": [bad, good, {**good, "usb_vid": "0x1258A", "usb_pid": "0x0016"}]}}))  # that one is 258a:0016 for OpenRGB
            found = json.loads((server._settings("", untried.names({})) / "OpenRGB.json").read_text())
            detectors = found["Detectors"].pop("detectors")
            if found != {"Theme": {"theme": "dark"}, "Detectors": {"initial_detection_delay_ms": 5}, kind: {"devices": [good]}} or detectors != {**dict.fromkeys((*SHARED, *server.OURS), False), "Another": False, "One more": True}:
                wrong.append((kind, bad, found, len(detectors)))
    for odd in {"devices": 5}, {"devices": {"a": good}}, [good], "text":
        theirs.write_text(json.dumps({**rest, "QMKVialRGBDevices": odd}))
        found = json.loads((server._settings("", untried.names({})) / "OpenRGB.json").read_text())
        if found["Detectors"]["detectors"].get("Another") is not False or found["Theme"] != rest["Theme"] or good["name"] in json.dumps(found):
            wrong.append(odd)
    check("settings", not wrong, f"{2 * len(strange) + 4} files, wrong: {wrong[:3]}")
    command, program, answers = WORK / "never", server.program, []
    command.write_text(f"#!/bin/sh\ntouch {WORK}/ran\nexec sleep 60\n")
    command.chmod(0o755)
    server.program = lambda: ("own copy", [str(command)])
    try:
        for text in '{"Detectors": {"detectors": {"Another": false}', '[]', '{"Detectors": 5}', '{"Detectors": {"detectors": ["Another"]}}':
            theirs.write_text(text)
            answers.append(server.start(True, None))
            time.sleep(.2)
            server.stop()
        theirs.write_bytes(b"\xef\xbb\xbf" + json.dumps(rest).encode())  # with a byte order mark, which OpenRGB reads
        marked = json.loads((server._settings("", ()) / "OpenRGB.json").read_text())
    finally:
        server.program, server.DATA = program, data
    theirs.unlink()
    check("settings", all(str(theirs) in answer for answer in answers) and not (WORK / "ran").exists() and marked["Theme"] == rest["Theme"], f"not to be read: {answers[0]!r}, started {(WORK / 'ran').exists()}")


def nameless():
    ten = sorted(number for number, product in MODELS.items() if "openrgb" not in product)
    folder, before, wrong = WORK / "proc", server.PROC, []
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "4242").mkdir(parents=True)
    (folder / "4242/stat").write_text("4242 (openrgb) S 1 4242 4242 0")
    (folder / "4242/comm").write_text("openrgb\n")
    server.PROC = folder
    try:
        for product in ten:
            unplug()
            simulated = plug(product)
            try:
                [light.release() for light in razer.find(set(), {"untried": [f"1532:{product:04x}"]})]
                wrong.append(f"{product:04x}")
            except NotReady as error:
                wrong += [f"{product:04x}: {error}"] if "did not start" not in str(error) or sent(simulated) else []
    finally:
        server.PROC = before
    check("nameless", len(ten) == 10 and not wrong, f"{len(ten)} models wait, wrong: {wrong}")

    # An OpenRGB of the future, started by this app: it has the device, under a name that nobody here knows.
    class Future:
        local, version, lights, leaving, lock, address = True, 6, 0, False, threading.Lock(), f"localhost:{server.PORT}"
        found = [types.SimpleNamespace(usb=f"1532:{ten[0]:04x}", id=f"1532:{ten[0]:04x}", name="Razer Something New", usable=True, location="HID: 1-1",
                                       kind="other", zones=[], size=1, colors=[], active=0, direct=0, firmware="", serial="")]
        socket = types.SimpleNamespace(close=lambda: None)

        def check(self):
            pass
    chosen, stops, left = {"on": True, "untried": [f"1532:{ten[0]:04x}"]}, [], [untried.names({"untried": [f"1532:{ten[0]:04x}"]})]
    keep = openrgb_._client, server.ours, server.left_out, server.stop
    server.ours, server.left_out, server.stop = lambda: 77, lambda: left[0], lambda: stops.append(1)
    try:
        openrgb_._client = Future()
        first = openrgb_.find(set(), chosen)
        told = untried.names(chosen)
        left[0], openrgb_._client = told, Future()  # it started again with that name switched off, and has the device all the same
        try:
            second = openrgb_.find(set(), chosen)
        except NotReady as error:
            second = str(error)
        other = untried.names({"untried": []})
    finally:
        openrgb_._client, server.ours, server.left_out, server.stop = keep
        getattr(untried, "learned", {}).clear()
    check("nameless", first == [] and stops == [1] and "Razer Something New" in told and "Razer Something New" not in other and isinstance(second, str), f"started again {len(stops)} time; told {sorted(set(told) - set(other))}; then {second!r}")


def twins():
    product, other = [number for number, entry in MODELS.items() if entry["protocol"]["frame"] == "extended"][:2]
    unplug()
    folders, keyboard = [plug(product, number=number) for number in (70, 71)], [plug(V4, number=number) for number in (72, 73)]
    lit = hub.Hub({"untried": {"on": [f"1532:{product:04x}"]}}, {"razer": razer.find})
    id = f"1532:{product:04x}"
    want = {id, id + "#2", "1532:0287", "1532:0287#2"}
    try:
        both = until(10, lambda: {device.id for device in lit.devices} == want)
        shapes_ = {device.id: device.rows * device.columns for device in lit.devices}
        frame = {device: bytes([40 * (i + 1)]) * (3 * size) for i, (device, size) in enumerate(sorted(shapes_.items()))}
        lit.draw(frame)

        def shows(folder, value):
            return any(bytes([value]) * 3 in report[8:88] for report in sent(folder)[-3:])
        order = sorted(shapes_)
        own = until(3, lambda: all(shows(folder, 40 * (order.index(name) + 1)) for folder, name in ((folders[0], id), (folders[1], id + "#2"), (keyboard[0], "1532:0287"), (keyboard[1], "1532:0287#2")) if name in order))
        opened = lambda: sum(os.readlink(entry).startswith(str(folders[1])) for entry in Path("/proc/self/fd").glob("*") if entry.is_symlink())  # noqa: E731
        shutil.rmtree(folders[0])
        lit.draw({device: bytes(3 * size) for device, size in shapes_.items()})
        until(12, lambda: id not in {device.id for device in lit.devices})
        time.sleep(4)  # it was looked for again
        after = {device.id for device in lit.devices}, opened()
        folders[0] = plug(product, number=70)
        again = until(12, lambda: {device.id for device in lit.devices} == want)
    finally:
        lit.close()
    check("twins", both and own and after == (want - {id}, 1) and again, f"both lit {both}, own colors {own}, without the first {after}, plugged in again {again}")


def beside():
    unplug()
    keyboard, others = plug(V4), []
    for n, (vendor, product, interface) in enumerate(key for key in setup.LIGHTS if key[0] != "1532"):
        others.append(plug(int(product, 16), int(interface, 16), number=300 + n))
        entry = others[-1] / "device/uevent"
        entry.write_text(entry.read_text().replace("00001532", f"0000{vendor.upper()}"))
    there, lights = {number for number, *_ in setup.interfaces()}, []
    try:
        lights = razer.find(set(), {})
        found = [light.device.id for light in lights]
    except Exception as error:  # what the hub would show
        found = repr(error)
    for light in lights:
        light.release()
    check("beside", found == ["1532:0287"] and "1038:1146" in there and there == {":".join(key[:2]) for key in setup.LIGHTS if key[0] != "1532"} | {"1532:0287"} and not any(map(sent, others)) and sent(keyboard), f"{len(others)} others; found {found}")


def refuses():
    product = next(iter(MODELS))
    unplug()
    folder = plug(product)
    lit = hub.Hub(OPTIONS, {"razer": razer.find})
    id, states, step = f"1532:{product:04x}", [], 0
    try:
        until(5, lambda: lit.devices)

        def says(good, seconds=4):
            def once():
                nonlocal step
                step += 1
                lit.draw({device.id: colors(device.rows, device.columns, step) for device in lit.devices})
                return (lit.lights()[id]["state"] == "Lit") == good
            right = until(seconds, once)
            states.append(lit.lights()[id]["state"])
            return right
        says(False, .5)
        first = states == ["Lit"]
        (folder / "mute").touch()
        no = says(False)
        (folder / "mute").unlink()
        yes = says(True)
        known_ = {report[6:8] for *_, report in wanted([product])[product]}
        strange = [report[:12].hex() for report in sent(folder) if report[6:8] not in known_]
    finally:
        lit.close()
    check("refuses", first and no and yes and not strange, f"{states}, {len(strange)} other reports")


def battery():
    from make_catalog import hardware
    there = {attribute("USB_PID") for *_, attribute in hardware(SOURCE) if "get_battery" in attribute("METHODS")} & set(MODELS)
    ours = {number for number, product in MODELS.items() if product.get("battery")}
    check("battery", there and ours == there, f"{len(ours)} models, {len(ours ^ there)} wrong")


def pictures_of(product, folder):
    """How often a frame was shown."""
    return sum(report[6:8] in (b"\x0f\x02", b"\x03\x0a") for report in sent(folder))


def still():
    counts = {}
    for name in "Basilisk V3 Pro (Wireless)", "BlackWidow V3 Pro (Wireless)", "BlackWidow V3":
        product = next(number for number, entry in MODELS.items() if entry["name"] == f"Razer {name}")
        unplug()
        folder = plug(product)
        light, = razer.find(set(), ON)
        size, begin = (light.device.rows, light.device.columns), time.monotonic()
        while time.monotonic() - begin < 2.5:
            light.draw(colors(*size))
            time.sleep(.03)
        same_, before = pictures_of(product, folder), time.monotonic()
        light.draw(colors(*size, 3))
        counts[name] = same_, pictures_of(product, folder) - same_
        light.release()
    check("still", [*counts.values()][:2] == [(1, 1)] * 2 and counts["BlackWidow V3"][0] in (3, 4) and counts["BlackWidow V3"][1] == 1, f"standing still, then a new one: {counts}")


def pauses():
    result = {}
    for name in "Basilisk V3 Pro (Wireless)", "BlackWidow V3":
        product = next(number for number, entry in MODELS.items() if entry["name"] == f"Razer {name}")
        for state in "busy", "asleep":
            unplug()
            folder = plug(product)
            light, = razer.find(set(), ON)
            size, step = (light.device.rows, light.device.columns), 0

            def draws(seconds, ends=lambda: False):
                nonlocal step
                begin = time.monotonic()
                while time.monotonic() - begin < seconds and not ends():
                    step += 1
                    light.draw(colors(*size, step % 50))
                    time.sleep(.03)
                return time.monotonic() - begin
            draws(.5)
            (folder / state).touch()
            before = pictures_of(product, folder)
            draws(3)
            many, said = pictures_of(product, folder) - before, light.state
            (folder / state).unlink()
            took = draws(8, lambda: light.state is None)
            before = pictures_of(product, folder)
            draws(1)
            result[f"{name} {state}"] = many, said, round(took, 1), pictures_of(product, folder) - before
            light.release()
    check("pauses", all(0 < many <= 6 and said and took < 6 and after >= 3 for many, said, took, after in result.values()), str(result))


def access():
    unplug()
    product = next(iter(MODELS))
    folder, _ = plug(product), plug(V4)
    os.chmod(folder / "node", 0)
    lights = razer.find(set(), ON)
    first = [light.device.id for light in lights]
    try:
        razer.find(set(first), ON)
        fix = "nothing"
    except NotReady as error:
        fix = error.fix
    no = setup.done("access")
    os.chmod(folder / "node", 0o600)
    second = razer.find(set(first), ON)
    [light.release() for light in [*lights, *second]]
    check("access", first == ["1532:0287"] and fix == "access" and not no and len(second) == 1 and setup.done("access"), f"{first}, then {fix}, then {[light.device.id for light in second]}")


def gate():
    """All reports of all models, for razer_check.c: product, interface, pause, rows, columns, how many, and the reports."""
    data = b"".join(product.to_bytes(2, "little") + bytes((entry["protocol"]["interface"], entry["protocol"]["rows"], entry["protocol"]["columns"], len(reports)))
                    + entry["protocol"]["pause"].to_bytes(4, "little") + b"".join(reports)
                    for product, entry in MODELS.items() for reports in [without_twins([report for *_, report in asked[product]])])
    (WORK / "reports").write_bytes(data)
    run = subprocess.run(["sh", HERE / "tests/native/razer_check.sh", WORK / "reports"], capture_output=True, text=True, env={**os.environ, "LD_PRELOAD": ""})
    print(run.stdout + run.stderr, end="")
    check("gate", run.returncode == 0 and "PASS" in run.stdout, f"{len(MODELS)} models")


def main():
    print(f"{len(MODELS)} models: { {name: sum(product['protocol']['frame'] == name for product in MODELS.values()) for name in ('extended', 'extended exact', 'standard', 'one row')} }")
    if not SOURCE:
        skipped.append("everything against OpenRazer: set OPENRAZER_SRC")
        parts = known, lists, shapes_, busy, slow, keys, held, running, older, settings, nameless, access
    else:
        parts = smoke, known, same, *([openrgb] if RGB else ()), lists, gate, shapes_, hub_, busy, slow, keys, held, untried_, broken, late, running, older, settings, nameless, twins, beside, refuses, battery, still, pauses, access
        parts = [part for part in parts if part.__name__.strip("_") in sys.argv[1:]] or parts
        skipped.extend([] if RGB else ["openrgb: set OPENRGB_SRC"])
    for part in parts:
        part()
    unplug()
    print("Razer check:", f"FAIL {failed}" if failed else "PASS", *(f"\nNOT RUN: {part}" for part in skipped))
    return bool(failed)


sys.exit(main())
