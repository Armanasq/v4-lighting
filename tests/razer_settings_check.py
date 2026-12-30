#!/usr/bin/env python3
"""Check what Razer mice and keyboards keep themselves (resolution, polling rate, sleep time, battery ...), against simulated devices.

    OPENRAZER_SRC=/path/to/openrazer /usr/bin/python3 tests/razer_settings_check.py [part ...]

Needs a C compiler. No real device is opened: the driver only sees folders in a temporary directory, and tests/support/fake_hidraw.c answers for
them. The known answer is OpenRazer's own C code, compiled outside the kernel by tests/support/openrazer_reports.py with its VARSTORE as it is.

Pass criteria, written before the first run:
 smoke     one mouse, the Basilisk V3 Pro (1532:00ab), which has every setting. A message as the window leaves it goes through the service's
           adjust(), a real Hub and the driver to the simulated mouse. Every report about a setting is, in all 90 bytes, what OpenRazer sends to write
           or read the same value, and nothing else is sent but frames, versions and the hand-back. What the window is told is what OpenRazer's
           own code reads from the same answer of the mouse. A driver with one wrong byte (the storage byte of the resolution) must fail this.
 lists     for every mouse and keyboard that OpenRazer's service lists, and every setting: the driver has it, with the same largest resolution and the
           same rates, or docs/research/coverage/razer.json says why not. No setting is in the driver that OpenRazer doesn't list.
 every     every setting of every model of the driver, read and changed to its least, its most and one between (every rate): each report is OpenRazer's,
           byte for byte and in its order, and OpenRazer's own code reads the same value from the memory of the simulated device afterwards.
 noticed   the comparison of "every" finds each of these in the reports of one model: another storage byte, transaction, size, value and an extra report.
 refused   what no device can take (resolution 0, 99, or below 106 where it is one byte, more than the most, across but not along, no stage, six stages, an active one that is not there, 59 and
           901 s, 26 %, rates of other models, text, true, half a number) is "invalid", and nothing is sent, neither by controls.py nor by the driver alone.
 told      a mouse that ignores a change, one that says no, one that sleeps and one that is always busy: the window is told so, with the value that
           the mouse has, if it can be read. Nothing is sent twice. The light goes on after that.
 agreed    before the user agreed, reading works and no change is sent, also from a message that says it may. Messages that make no sense change nothing.
 wear      the value that a device has is neither sent nor counted. After 40 changes in a day none is sent and the window is told why, also
           when the light was opened anew. A change that can't be counted is not sent. 20 changes in a second lead to at most 3 writes, and the last one stays.
 battery   asked for at most once in 5 minutes, one question after a frame, and not while the mouse sleeps. A charge of 0 counts as not known.
           Nothing but that is asked before the window asks. A mouse whose settings were changed gets nothing but its light effect at the end.
 unlit     a mouse that the app does not light, with a resolution of one byte each way: the Naga Epic (1532:001f). Before it is switched on nothing
           is sent. Switched on, the hub has it, it is no device of the desk, and no frame or light effect goes to it. Every other report is, in all 90
           bytes, what OpenRazer's driver sends for the bytes that its service makes of the values (the service's two functions, run as they are), and
           what the window is told is what the service makes of the mouse's answer: 1650 dpi become 1641. Letting it go sends nothing, and unplugged
           it is gone from the hub. Over every resolution from 100 to 6750 and every byte, v4hid.c converts as the service does.
 light     the BlackWidow V4 and the Goliathus Extended, which were tried: each effect of the driver with each direction or speed, stored: 23 and 10 (6 without, wave and wheel 2, press 4, three of stars 3; the pad has no wave, wheel and stars). It is one report, in all
           90 bytes what OpenRazer sends for that effect with its VARSTORE as it is, and the same one with another storage byte is not. Storing the same again
           sends and counts nothing. Tried and not stored, the same report has storage 0, and is not counted. Nothing is stored before the user agreed.
           After a frame, a stored effect is seen for 4 s, then frames go on, in full. The end of the app sends the stored effect with storage 0, also
           after it was started anew, and a file with nonsense in it leads to the spectrum. After 40 in a day or 1000 in a year nothing is stored. In the whole part no other report has
           a storage byte of 1. The driver alone stores no frame, no effect that the pad does not have, and none twice within a second.
 late      the BlackWidow V4 is busy for 30 ms with each change, and then for 400 ms, longer than the driver waits. A new polling rate is written once, counted once
           and called done, as reading it back shows, and nothing puts the old one back at the end. An effect that is stored with 30 ms is remembered.
 blackwidow the BlackWidow V4, which was tried: its polling rate goes the same way and stays after the hand-back, all else is as before.
"""
import ctypes
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent.parent
SOURCE = Path(os.environ["OPENRAZER_SRC"]).resolve() if os.environ.get("OPENRAZER_SRC") else None
if "V4_HIDRAW" not in os.environ:  # start again with the simulated devices
    with tempfile.TemporaryDirectory(prefix="v4g") as folder:
        fake = Path(folder) / "fake.so"
        subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Werror", "-o", fake, HERE / "tests/support/fake_hidraw.c", "-ldl"], check=True)
        for name in ("run", "cache", "hidraw", "work"):
            (Path(folder) / name).mkdir(mode=0o700)
        sys.exit(subprocess.run([sys.executable, "-B", __file__, *sys.argv[1:]], timeout=600, env={
            **os.environ, "LD_PRELOAD": str(fake), "V4_HIDRAW": folder + "/hidraw", "XDG_RUNTIME_DIR": folder + "/run",
            "XDG_CACHE_HOME": folder + "/cache", "XDG_CONFIG_HOME": folder + "/config"}).returncode)

sys.path[:0] = [str(HERE), str(HERE / "tests/support")]
from openrazer_reports import owned  # noqa: E402
from openrazer_reports import settings as original  # noqa: E402

from v4.core import ipc, secrets  # noqa: E402
from v4.devices import controls, hub, untried, wear  # noqa: E402
from v4.devices.backends import razer  # noqa: E402
from v4.service.loop import Service  # noqa: E402

ROOT, WORK = Path(os.environ["V4_HIDRAW"]), Path(os.environ["V4_HIDRAW"]).parent / "work"
MODELS = {int(product["id"][5:], 16): product for product in razer.UNTRIED.values()}
MOUSE = bytes.fromhex("05010902a1010901a100050919012905150025017501950581029501750381010501093009311581257f7508950281060938950181 06c0c0")
untried.PROC = WORK / "nobody"  # no other program lights devices, whatever runs on this computer
failed = []

# {our name: (OpenRazer's file, class and command of the write)}. The resolution of a mouse with one byte each way is 0401, see command()
FILES = {"dpi": ("dpi", "0405"), "dpi_stages": ("dpi_stages", "0406"), "polling_rate": ("poll_rate", None), "sleep": ("device_idle_time", "0703"),
         "low_battery": ("charge_low_threshold", "0701"), "wheel_free": ("scroll_mode", "0214"), "wheel_faster": ("scroll_acceleration", "0216"),
         "wheel_smart": ("scroll_smart_reel", "0217"), "battery": ("charge_level", "0700"), "charging": ("charge_status", "0704")}


def check(name, passed, detail=""):
    print("PASS " if passed else "FAIL ", f"{name:<10}", detail, flush=True)
    if not passed:
        failed.append(name)


def until(seconds, condition):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(.02)
    return False


def plug(product, has):
    """A simulated device with these settings, {class and command of the write: its arguments}. Returns its folder."""
    shutil.rmtree(ROOT / f"hidraw{product}", ignore_errors=True)
    interface = {0x0287: 3, 0x0C02: 0}[product] if product in (0x0287, 0x0C02) else MODELS[product]["protocol"]["interface"]
    folder, place = ROOT / f"hidraw{product}", f"usb-0000:00:14.0-{product}/input{interface}"
    (folder / "device").mkdir(parents=True)
    (folder / "device/uevent").write_text(f"HID_ID=0003:00001532:0000{product:04X}\nHID_PHYS={place}\n")
    (folder / "device/report_descriptor").write_bytes(MOUSE)
    (folder / "device/driver").symlink_to("/sys/bus/hid/drivers/hid-generic")
    (folder / "identity").write_text(f"1532 {product:04x} {place}")
    (folder / "node").touch(), (folder / "sent").touch()
    for name, data in has.items():
        (folder / f"has-{name}").write_bytes(bytes(data).ljust(80, b"\0"))
    return folder


def sent(folder, start=0):
    """The reports that are not about light or the version."""
    data = (folder / "sent").read_bytes()
    return [r for r in (data[i:i + 90] for i in range(0, len(data), 90)) if r[6] not in (3, 0x0F) and r[6:8] != b"\0\x81"][start:]


def one_byte(product):
    """Whether this mouse takes and tells its resolution as one byte each way."""
    return razer.load().v4_has_gear(product, controls.GEAR.index("dpi")) >> 16


def command(product, name, has):
    """The class and command of the write of a setting: the file of the simulated device that holds it."""
    if name == "dpi" and one_byte(product):
        return "0401"
    return FILES[name][1] or ("0040" if "0040" in has else "0005")


def service():
    """The two functions of OpenRazer's service for a resolution of one byte each way, as they are. Returns (bytes it writes for two resolutions,
    resolutions it makes of the text that the driver gives it)."""
    text = (SOURCE / "daemon/openrazer_daemon/dbus_services/dbus_methods/nagahex.py").read_text()
    code = {}
    exec(text.replace("from openrazer_daemon.dbus_services import endpoint", "endpoint = lambda *a, **k: (lambda function: function)"), code)

    def run(function, content, *values):
        file = WORK / f"dpi-{os.getpid()}-{threading.get_ident()}"
        file.write_bytes(content)
        mouse = SimpleNamespace(DPI_MAX=50000, dpi=[0, 0], _testing=False, logger=logging.getLogger("razer"), get_driver_path=lambda name: file,
                                set_persistence=lambda *a: None)
        return code[function](mouse, *values), file.read_bytes()
    return lambda x, y: run("set_dpi_xy_byte", b"", x, y)[1], lambda text: run("get_dpi_xy_byte", text)[0]


def theirs(ask, product, name, value=None, answer=()):
    """(reports, what it says) of OpenRazer for writing this value, or for reading what the device answers."""
    byte = name == "dpi" and one_byte(product)
    if value is None:
        got = ask(product, FILES[name][0], "read", bytes(answer).ljust(80, b"\0"))
        return got and (got[0], service()[1](got[1]) if byte else understood(name, got[1]))
    two = lambda *numbers: b"".join(number.to_bytes(2, "big") for number in numbers)  # noqa: E731
    data = (service()[0](*value) if byte else two(*value) if name == "dpi" else bytes([value[0]]) + two(*value[1:]) if name == "dpi_stages" else
            str(int(value / 100 * 255)).encode() if name == "low_battery" else str(value).encode())  # as its service counts percent
    return ask(product, FILES[name][0], "write", data)


def understood(name, text):
    """What a file of OpenRazer's says, in our words. Percent as its service makes them."""
    if name == "dpi_stages":
        return [text[0], *(int.from_bytes(text[i:i + 2], "big") for i in range(1, len(text), 2))]
    if name == "dpi":
        return [int(part) for part in text.split(b":")]
    return round(int(text) / 255 * 100) if name in ("battery", "low_battery") else int(text)


FULL = {"0405": [1, 3, 32, 3, 32], "0401": [30, 30], "0406": [1, 2, 3, 1, 1, 144, 1, 144, 0, 0, 2, 3, 32, 3, 32, 0, 0, 3, 6, 64, 6, 64], "0005": [1], "0703": [1, 44], "0701": [38],
        "0214": [1, 0], "0216": [1, 0], "0217": [1, 1], "0700": [0, 128], "0704": [0, 1]}  # as OpenRazer's comments show the answers
CHANGES = {"dpi": [1650, 900], "dpi_stages": [3, 400, 400, 1650, 900, 30000, 100, 5000, 5000], "polling_rate": 500, "sleep": 600, "low_battery": 20, "wheel_free": 1,
           "wheel_faster": 1, "wheel_smart": 0}


class Desk:
    """The hub with a light, and the part of the service that takes the messages of the window."""
    def __init__(self, *ids, agreed=True):
        self.data = {"lights": {"untried": {"on": list(ids)}, "stores": {"on": list(ids) if agreed else []}}}
        self.hub = hub.Hub(self.data["lights"], {"razer": razer.find})
        self.ids = set(ids)
        there = lambda: {device.id for device in self.hub.devices} | {id for id, light in self.hub.lights().items() if light.get("unlit")}  # noqa: E731
        if not until(30, lambda: there() == self.ids):  # the first one waits for the compiler too. Asked before it is there, it would seem to have no settings
            self.hub.close()
            raise SystemExit(f"FAIL  the hub has {sorted(there())} after 30 s, not {sorted(self.ids)}")

    def draw(self, step=1):
        self.hub.draw({device.id: bytes([step % 256]) * (3 * device.rows * device.columns) for device in self.hub.devices})

    def facts(self, id):
        return self.hub.facts().get(id) or {}

    def ask(self, id, seconds=8, **message):
        """Leave a message as the window does, and draw until it is answered. Returns what the window is told."""
        before = self.facts(id)
        ipc.leave("adjust", json.dumps({"device": id, **message}))
        Service.adjust(SimpleNamespace(hub=self.hub, data=self.data, note=ipc.collect))
        step = 0

        def done():
            nonlocal step
            step += 1
            self.draw(step)
            now = self.facts(id)
            return now.get("told") != before_told if "set" in message else now.get("settings") is not before_settings
        before_told, before_settings = before.get("told"), before.get("settings")
        return until(seconds, done)


def goes_through(ask, product):
    """Read all, change all, one after the other. Returns a list of what is not as in OpenRazer."""
    id, wrong = f"1532:{product:04x}", []
    folder, desk = plug(product, FULL), Desk(f"1532:{product:04x}")
    try:
        if not desk.ask(id, read=True):
            return ["was not read"]
        facts, first = desk.facts(id), sent(folder)
        expected = {name: theirs(ask, product, name, answer=FULL[command or "0005"]) for name, (_, command) in FILES.items()}
        wrong += [f"{name} read as {facts['settings'].get(name)}, not {said}" for name, (_, said) in expected.items()
                  if facts["settings"].get(name) != said]
        wrong += [f"{len(first)} reports to read"] * (first != [report for name in facts["can"] for report in expected[name][0]])
        for name, value in CHANGES.items():
            start = len(sent(folder))
            answered, told = desk.ask(id, set=name, value=value), desk.facts(id)["told"]
            command = (folder / f"has-{FILES[name][1] or '0005'}").read_bytes()
            write, read = theirs(ask, product, name, value)[0], theirs(ask, product, name, answer=command)
            if not answered or told["error"] or desk.facts(id)["settings"][name] != value:
                wrong.append(f"{name}: {told}, {desk.facts(id)['settings'][name]}, not {value}")
            if read[1] != value:
                wrong.append(f"{name}: OpenRazer reads {read[1]}")
            ours = [report for report in sent(folder, start) if report[7] < 0x80]
            if ours != write:
                wrong.append(f"{name}: sent {[r[:16].hex(' ') for r in ours]}, not {[r[:16].hex(' ') for r in write]}")
            if not {report for report in sent(folder, start) if report[7] >= 0x80} <= {report for _, (reports, _) in expected.items() for report in reports}:
                wrong.append(f"{name}: a question that OpenRazer does not send")
            print(f"       {name:<13}{str(value):<56}{ours[0][:16].hex(' ') if ours else 'nothing'}  OpenRazer reads {read[1]}")
    finally:
        desk.hub.close()
    return wrong


def smoke():
    shutil.rmtree(secrets.folder(), ignore_errors=True)
    wrong = goes_through(ask, 0x00AB)
    counted = len(wear.changes("settings-1532-00ab.json"))
    check("smoke", not wrong and counted == len(CHANGES), f"{len(CHANGES)} settings changed and read back, {counted} counted; wrong: {wrong}")


def lists():
    theirs_, driver, wrong, many = owned(SOURCE, WORK, json.loads((HERE / "docs/research/coverage/razer.json").read_text())), razer.load(), [], 0
    for product in range(0x10000):
        ours = {number: driver.v4_has_gear(product, number) for number in range(-1, len(controls.GEAR) + 2) if driver.v4_has_gear(product, number)}
        want = {number: most or 1 for number, most, _ in theirs_.get(product, ())}
        if product == 0x0287:  # its polling rate is one of the settings of the models that were tried
            wrong += [] if want == {2: 0x17F} and controls.gear(driver, product) == {} and razer.Controls(driver, None, product).can["polling_rate"] == [125, 250, 500, 1000, 2000, 4000, 8000] else ["0287"]
            want = {}
        many += len(ours)
        wrong += [f"{product:04x}: {ours}, not {want}"] * (ours != want)
    check("lists", many > 300 and not wrong, f"{many} settings of {len(theirs_)} models, wrong: {wrong}")


VALUES = {"sleep": (60, 300, 900), "low_battery": (5, 15, 25), "wheel_free": (1, 0), "wheel_faster": (1, 0), "wheel_smart": (0, 1)}


def held(product, name, value):
    """What the mouse holds after it was given this value, as OpenRazer's service tells it."""
    if name == "dpi" and one_byte(product):
        return service()[1](b"%d:%d" % tuple(service()[0](*value)))
    return value


def values(name, can):
    if name == "polling_rate":
        return can
    least, most = can
    return {"dpi": ([least, least], [most, most], [1650, 900]), "dpi_stages": ([1, least, least], [5] + [most] * 10, CHANGES["dpi_stages"][:3] + [1650, 900, most, least])}.get(name) or VALUES[name]


def changed_everything(product, spoil=None):
    """(how many changes, what is wrong) for one model, with its driver alone. `spoil` changes the reports before they are compared."""
    has = {name: data for name, data in FULL.items()} | {"0040": [0, 8]}
    folder, driver, error = plug(product, has), razer.load(), ctypes.c_int()
    handle, wrong, many, spoil = driver.v4_open(str(folder / "node").encode(), ctypes.byref(error)), [], 0, spoil or (lambda reports: reports)
    device = controls.Controls(driver, handle, product)
    try:
        for name, can in device.gear.items():
            file = folder / ("has-" + command(product, name, {"0040"} if driver.v4_has_gear(product, 2) & 0x100 else set()))
            before = theirs(ask, product, name, answer=file.read_bytes())
            start = len(sent(folder))
            if device.get(name) != before[1] or spoil(sent(folder, start)) != before[0]:
                wrong.append(f"{name} is read in another way")
            for value in values(name, can) if can else ():
                start = len(sent(folder))
                while True:
                    try:
                        device.set(name, value)
                        break
                    except controls.TooSoon:
                        time.sleep(.05)
                writes, says = [r for r in sent(folder, start) if r[7] < 0x80], theirs(ask, product, name, answer=file.read_bytes())[1]
                if spoil(writes) != theirs(ask, product, name, value)[0]:
                    wrong.append(f"{name} {value}: {[r[:14].hex(' ') for r in writes]}")
                if says != held(product, name, value):
                    wrong.append(f"{name} {value}: OpenRazer reads {says}")
                many += bool(writes)
    except (controls.ControlError, OSError) as failure:
        wrong.append(f"{name}: {failure!r}")
    finally:
        driver.v4_close(handle)
    return many, wrong


def every():
    models = [product for product in MODELS if controls.gear(razer.load(), product)]
    with ThreadPoolExecutor(len(models)) as pool:  # they mostly wait: a second between two changes
        found = dict(zip(models, pool.map(changed_everything, models)))
    wrong = {f"{product:04x}": bad for product, (_, bad) in found.items() if bad}
    check("every", len(models) > 50 and not wrong, f"{len(models)} models, {sum(many for many, _ in found.values())} changes, wrong: {wrong}")


def noticed():
    def other(at, value):
        return lambda reports: [report[:at] + bytes([report[at] ^ value]) + report[at + 1:] for report in reports]
    spoils = {"storage": other(8, 1), "transaction": other(1, 0x20), "size": other(5, 1), "value": other(10, 1), "extra": lambda reports: reports + reports[-1:]}
    def missed_by(product):
        missed = [f"{product:04x} {name}" for name, spoil in spoils.items() if not changed_everything(product, spoil)[1]]
        return missed + [f"{product:04x} as it is"] * bool(changed_everything(product)[1])
    with ThreadPoolExecutor(2) as pool:  # each has its own simulated device; 001f: one byte each way
        missed = sum(pool.map(missed_by, (0x00B9, 0x001F)), [])
    check("noticed", not missed, f"{len(spoils)} mistakes in two models, missed: {missed}")

def refused():
    product, folder = 0x0091, plug(0x0091, {**FULL, "0040": [0, 8]})
    driver, error = razer.load(), ctypes.c_int()
    handle = driver.v4_open(str(folder / "node").encode(), ctypes.byref(error))
    device, start = controls.Controls(driver, handle, product), len(sent(folder))
    bad = {"dpi": ([0, 0], [99, 800], [800, 99], [800, 0], [20001, 800], [800, 65536 + 800], [800], [800, 800, 800], [], 800, "800", [800.0, 800], [True, 800], None, {"0": 800}),
           "dpi_stages": ([0, 800, 800], [2, 800, 800], [1], [1, 800], [1, *[800] * 12], [1, 0, 0], [1, 800, 800, 800, 0], [257, 800, 800], [-1, 800, 800]),
           "polling_rate": (0, 250, 1500, 16000, -1, "500", 500.0, True, [500], None), "sleep": (300,), "battery": (50,), "charging": (1,), "nonsense": (1,), "wheel_free": (1,)}
    kinds = {f"{name} {value}": [answer["error"] for answer in device.request({"id": 1, "set": name, "value": value, "keep": True})] for name, all_ in bad.items() for value in all_}
    wrong = [what for what, kind in kinds.items() if kind != ["invalid"]]
    codes = []
    for name in ("dpi", "dpi_stages", "polling_rate"):  # and the driver alone, as if controls.py let all of them through
        for value in bad[name]:
            numbers = value if isinstance(value, list) and name != "polling_rate" else [value]  # there the driver only knows numbers
            if all(type(number) is int for number in numbers):
                codes.append(driver.v4_set_gear(device.device, controls.GEAR.index(name), (ctypes.c_int * max(1, len(numbers)))(*numbers), len(numbers)))
    codes += [driver.v4_set_gear(device.device, 0, None, 2), driver.v4_set_gear(device.device, 8, (ctypes.c_int * 1)(1), 1), driver.v4_set_gear(device.device, 10, (ctypes.c_int * 1)(500), 1)]
    driver.v4_close(handle)
    other = plug(0x001F, FULL)  # one byte each way: 100 to 105 would set 79
    handle = driver.v4_open(str(other / "node").encode(), ctypes.byref(error))
    device, begin = controls.Controls(driver, handle, 0x001F), len(sent(other))
    for value in ([0, 0], [100, 800], [800, 105], [5601, 800], [800], 800, [65536 + 800, 800]):
        kinds[f"one byte {value}"] = [answer["error"] for answer in device.request({"id": 1, "set": "dpi", "value": value, "keep": True})]
    wrong = [what for what, kind in kinds.items() if kind != ["invalid"]]
    codes += [driver.v4_set_gear(device.device, 0, (ctypes.c_int * len(value))(*value), len(value)) for value in ([0, 0], [105, 800], [800, 6000], [800], [800, 800, 800])]
    driver.v4_close(handle)
    wrong += ["the mouse of one byte got a report"] * (len(sent(other)) != begin)
    check("refused", not wrong and all(code < 0 for code in codes) and sent(folder)[start:] == [], f"{len(kinds)} by controls.py, {len(codes)} by the driver, {len(sent(folder)) - start} reports; let through: {wrong}")


def told():
    wrong, id, words = [], "1532:00ab", {}
    for state, kind, reads in (("deaf", "ignored", [800, 800]), ("mute", "unsupported", None), ("asleep", "silent", None), ("busy", "silent", None)):
        shutil.rmtree(secrets.folder(), ignore_errors=True)
        folder, desk = plug(0x00AB, FULL), Desk(id)
        try:
            desk.ask(id, read=True)
            (folder / state).touch()
            start = len(sent(folder))
            desk.ask(id, set="dpi", value=[1600, 1600])
            facts, writes = desk.facts(id), [r for r in sent(folder, start) if r[7] < 0x80]
            words[state] = facts["told"] and facts["told"]["message"]
            if (facts["told"] or {}).get("error") != kind or facts["settings"]["dpi"] != reads or len(writes) != (state == "deaf"):
                wrong.append((state, facts["told"], facts["settings"]["dpi"], len(writes)))
            (folder / state).unlink()
            lit = until(8, lambda: desk.draw(int(time.monotonic() * 30)) or desk.hub.lights().get(id, {}).get("state") == "Lit")
            if not lit or not desk.ask(id, set="dpi", value=[1600, 1600]) or desk.facts(id)["told"]["error"] or desk.facts(id)["settings"]["dpi"] != [1600, 1600]:
                wrong.append((state, "and afterwards", lit, desk.facts(id)["told"]))
        finally:
            desk.hub.close()
    check("told", not wrong, f"{words}, wrong: {wrong}")


def agreed():
    id, folder = "1532:00ab", plug(0x00AB, FULL)
    desk = Desk(id, agreed=False)
    try:
        read, start = desk.ask(id, read=True), len(sent(folder))
        quiet = not desk.ask(id, 1.5, set="dpi", value=[1600, 1600], keep=True, may=True, agreed=True)
        for text in ("", "nonsense", "[]", "7", "null", '{"device": 7, "read": true}', '{"device": "1532:9999", "read": true}', '{"device": "1532:00ab"}', '{"device": "1532:00ab", "read": 1}',
                     '{"device": "1532:00ab", "set": ["dpi"], "value": [1600, 1600]}', '{"device": "1532:00ab", "effect": "wave", "option": 1}', "[" * 100000):
            ipc.leave("adjust", text)
            Service.adjust(SimpleNamespace(hub=desk.hub, data=desk.data, note=ipc.collect))
        desk.data["lights"]["stores"]["on"] = [id]
        for message in ({"set": "brightness", "value": 1}, {"set": "battery", "value": 1}, {"effect": "wave", "option": 1}, {"set": None}):
            ipc.leave("adjust", json.dumps({"device": id, **message}))
            Service.adjust(SimpleNamespace(hub=desk.hub, data=desk.data, note=ipc.collect))
        time.sleep(1)
        more, lit = len(sent(folder)) - start, desk.hub.lights()[id]["state"]
        check("agreed", read and quiet and not more and lit == "Lit" and desk.ask(id, set="dpi", value=[1600, 1600]), f"read {read}, no answer {quiet}, {more} reports, {lit}; after the yes it is changed")
    finally:
        desk.hub.close()


def wears():
    id, file, wrong = "1532:00ab", "settings-1532-00ab.json", []
    shutil.rmtree(secrets.folder(), ignore_errors=True)
    folder, desk = plug(0x00AB, FULL), Desk(id)

    def writes():
        return sum(report[7] < 0x80 for report in sent(folder))
    try:
        desk.ask(id, read=True)
        desk.ask(id, set="dpi", value=[800, 800])
        wrong += ["the same value was sent or counted"] * bool(writes() or wear.changes(file))
        for number in range(20):  # as from a slider that is dragged and lets go again and again
            ipc.leave("adjust", json.dumps({"device": id, "set": "dpi", "value": [1000 + number, 1000]}))
            Service.adjust(SimpleNamespace(hub=desk.hub, data=desk.data, note=ipc.collect))
            time.sleep(.05)
            desk.draw(number)

        def settled():  # there and answered: the value is known before the answer is
            desk.draw(int(time.monotonic() * 30))
            facts = desk.facts(id)
            return facts["settings"]["dpi"] == [1019, 1000] and facts["told"]["count"] == writes() + 1
        last = until(5, settled)
        many = writes(), len(wear.changes(file))
        wrong += [f"20 changes: {many}, the last one there {last}"] * (not last or many[0] > 3 or many[0] != many[1])
        wear.changes(file, wear.MOST - many[1] - 1)
        desk.ask(id, set="dpi", value=[2000, 2000])
        wrong += ["the last one of the day"] * (desk.facts(id)["settings"]["dpi"] != [2000, 2000])
        for again in range(2):
            now = writes()
            desk.ask(id, set="dpi", value=[3000, 3000])
            wrong += [f"after {wear.MOST}: {desk.facts(id)['told']}"] * (writes() != now or desk.facts(id)["told"]["error"] != "used up" or desk.facts(id)["settings"]["dpi"] != [2000, 2000])
            said = desk.facts(id)["told"]["message"]
            if not again:
                desk.hub.close()
                desk = Desk(id)
        shutil.rmtree(secrets.folder())
        secrets.folder().write_text("no folder")  # so nothing can be written there
        now = writes()
        desk.ask(id, set="dpi", value=[3000, 3000])
        wrong += [f"not counted: {desk.facts(id)['told']}"] * (writes() != now or desk.facts(id)["told"]["error"] not in ("uncounted", "used up"))
        lit = desk.hub.lights()[id]["state"]
        check("wear", not wrong and lit == "Lit", f"{many[0]} writes for 20 changes; {said!r}; {desk.facts(id)['told']['message']!r}; wrong: {wrong}")
    finally:
        desk.hub.close()
        if secrets.folder().is_file():
            secrets.folder().unlink()


def battery():
    id, usual, wrong = "1532:00ab", razer.BATTERY, []
    razer.BATTERY = .5, 1.
    folder, desk = plug(0x00AB, FULL), Desk(id)

    def asks():
        return [report[7] for report in sent(folder)]
    try:
        begin = time.monotonic()
        until(3.2, lambda: desk.draw(int(time.monotonic() * 30)))
        found, facts = asks(), desk.facts(id)["settings"]
        wrong += [f"{len(found)} questions: {found}"] * (found[:2] != [0x80, 0x84] or not 4 <= len(found) <= 6 or set(found) != {0x80, 0x84})
        wrong += [str(facts)] * (facts != {"battery": 50, "charging": 1})
        data = (folder / "sent").read_bytes()
        kinds = [data[i + 6] for i in range(0, len(data), 90)]
        wrong += ["two questions without a frame between"] * any(a == b == 7 for a, b in zip(kinds, kinds[1:]))
        (folder / "asleep").touch()
        time.sleep(.2)
        until(1, lambda: desk.draw(int(time.monotonic() * 30)))
        many = len(asks())
        until(2.5, lambda: desk.draw(int(time.monotonic() * 30)))
        wrong += [f"{len(asks()) - many} questions while it slept"] * (len(asks()) != many)
        (folder / "asleep").unlink()
        (folder / "has-0700").write_bytes(bytes(80))
        empty = until(8, lambda: desk.draw(int(time.monotonic() * 30)) or desk.facts(id)["settings"]["battery"] is None)
        wrong += ["0 is shown as a charge"] * (not empty)
        took = time.monotonic() - begin
        desk.ask(id, set="sleep", value=600)
        many = len(sent(folder))
        desk.hub.close()
        wrong += [f"{report[:12].hex()} at the end" for report in sent(folder, many)]
    finally:
        desk.hub.close()
        razer.BATTERY = usual
    check("battery", not wrong and usual[1] >= 300, f"{len(asks())} questions in {took:.0f} s with 1 s between, usually {usual[1]} s; wrong: {wrong}")


def unlit():
    id, product, wrong = "1532:001f", 0x001F, []
    shutil.rmtree(secrets.folder(), ignore_errors=True)
    folder, desk = plug(product, FULL), Desk()
    time.sleep(1.5)
    wrong += ["something was sent before it was switched on"] * bool((folder / "sent").read_bytes() or desk.hub.lights())
    desk.hub.close()
    desk = Desk(id)
    try:
        wrong += ["not found, a device of the desk, or counted as lit"] * (not desk.hub.lights().get(id, {}).get("unlit") or bool(desk.hub.devices) or desk.hub.status()[0])
        if not desk.ask(id, read=True):
            wrong.append("was not read")
        facts = desk.facts(id)
        files = {name: command(product, name, set()) for name in facts.get("can", ())}
        wrong += [f"it has {list(files)}"] * (list(files) != ["battery", "charging", "dpi", "polling_rate", "sleep", "low_battery"] and
                                             set(files) != {"dpi", "polling_rate", "sleep", "low_battery", "battery", "charging"})
        expected = {name: theirs(ask, product, name, answer=(folder / f"has-{file}").read_bytes()) for name, file in files.items()}
        wrong += [f"{name} read as {facts['settings'].get(name)}, not {said}" for name, (_, said) in expected.items() if facts["settings"].get(name) != said]
        wrong += ["other reports to read"] * (sent(folder) != [report for name in files for report in expected[name][0]])
        for name in ("dpi", "polling_rate", "sleep", "low_battery"):
            value, start = CHANGES.get(name), len(sent(folder))
            answered, told = desk.ask(id, set=name, value=value), desk.facts(id)["told"]
            write, says = theirs(ask, product, name, value)[0], held(product, name, value)
            ours = [report for report in sent(folder, start) if report[7] < 0x80]
            if not answered or told["error"] or desk.facts(id)["settings"][name] != says or ours != write:
                wrong.append(f"{name}: {told}, {desk.facts(id)['settings'][name]}, not {says}; sent {[r[:14].hex(' ') for r in ours]}, not {[r[:14].hex(' ') for r in write]}")
            print(f"       {name:<13}{str(value):<14}{str(says):<14}{ours[0][:14].hex(' ') if ours else 'nothing'}")
        start, many = len(sent(folder)), len(wear.changes("settings-1532-001f.json"))
        desk.ask(id, set="dpi", value=[1650, 900])  # it holds the step for that already
        wrong += ["a value that is held was sent or counted"] * any(r[7] < 0x80 for r in sent(folder, start)) + ["counted"] * (len(wear.changes("settings-1532-001f.json")) != many)
        every = (folder / "sent").read_bytes()
        reports = [every[i:i + 90] for i in range(0, len(every), 90)]
        wrong += ["a report about light"] * (len(reports) - len(sent(folder)) != sum(r[6:8] == b"\0\x81" for r in reports))
        start = len(every)
        desk.hub.close()
        wrong += ["something was sent when it was let go"] * ((folder / "sent").stat().st_size != start)
        desk = Desk(id)
        shutil.rmtree(folder)
        wrong += ["still there after it was pulled out"] * (not until(8, lambda: desk.draw() or id not in desk.hub.lights()))
    finally:
        desk.hub.close()
    write, read = service()
    driver = razer.load()
    other = [dpi for dpi in range(100, 6751) if driver.v4_held(product, dpi) != read(b"%d:%d" % tuple(write(dpi, dpi)))[0]]
    wrong += [f"{len(other)} resolutions are converted in another way, from {other[:5]}"] * bool(other)
    check("unlit", not wrong, f"{counted if (counted := len(wear.changes('settings-1532-001f.json'))) else 0} changes counted; wrong: {wrong}")


def blackwidow():
    id, folder, desk = "1532:0287", plug(0x0287, {}), Desk("1532:0287")
    try:
        before, can = desk.facts(id)["settings"], desk.facts(id)["can"]
        start = len(sent(folder))
        answered, facts = desk.ask(id, set="polling_rate", value=500), desk.facts(id)
        writes = [report for report in sent(folder, start) if report[7] < 0x80]
    finally:
        desk.hub.close()
    after = [report for report in sent(folder, start) if report[6:8] == b"\0\x40"]
    right = original(SOURCE, WORK)(0x0287, "poll_rate", "write", b"500")[0]
    check("blackwidow", answered and list(can) == ["polling_rate"] and facts["settings"] == {**before, "polling_rate": 500} and writes == right == after, f"{before} -> {facts['settings']}, {len(after)} write")


def effects(product):
    """[(a message as the window leaves it, OpenRazer's file, what a program writes to it)] of every effect that the driver has."""
    red, blue, found = [255, 0, 16], [1, 2, 254], []
    for name, about in controls.abilities(razer.load(), product)["effects"].items():
        for option in range(1, about["options"] + 1) or [0]:
            colors = [red, blue][:about["colors"]]
            kind, data = name.partition("_")[0], b"".join(map(bytes, colors))
            file = {"breathing": "breath"}.get(kind, kind)
            found.append(({"effect": name, "option": option, "colors": colors}, "matrix_effect_" + file,
                          bytes([option]) + data if kind in ("reactive", "starlight") else str(option).encode() if kind in ("wave", "wheel") else data or b"1"))
    return found


def light():
    wrong, many = [], 0

    def reports(folder, start=0):
        data = (folder / "sent").read_bytes()
        return [data[i:i + 90] for i in range(0, len(data), 90)][start:]

    def ran(folder, start=0):
        """Its effects, without the order to show a frame."""
        return [r for r in reports(folder, start) if r[6:8] == b"\x0f\2" and r[10] != 8]
    for product, count in ((0x0287, 23), (0x0C02, 10)):
        shutil.rmtree(secrets.folder(), ignore_errors=True)
        id, file, year = f"1532:{product:04x}", f"settings-1532-{product:04x}.json", f"settings-year-1532-{product:04x}.json"
        every, folder, usual, razer.SEEN = effects(product), plug(product, {}), razer.SEEN, .1
        wrong += [f"{id}: {len(every)} effects to compare, not {count}"] * (len(every) != count)
        desk = Desk(id, agreed=False)
        try:
            def leave(desk=None, seconds=8, desk_=desk, **message):
                desk = desk or desk_
                before = desk.facts(id)["told"]
                ipc.leave("adjust", json.dumps({"device": id, **message}))
                Service.adjust(SimpleNamespace(hub=desk.hub, data=desk.data, note=ipc.collect))
                until(seconds, lambda: desk.draw(int(time.monotonic() * 30)) or desk.facts(id)["told"] != before)
                return desk.facts(id)["told"]
            wave = {"effect": "spectrum", "option": 0, "colors": []}
            leave(seconds=1.5, **wave, store=True)
            leave(seconds=1.5, **wave, store=1)
            wrong += [f"{id}: something was sent before the user agreed: {[r[6:14].hex() for r in ran(folder) if r[8]]}"] * any(r[8] for r in ran(folder))
            start = len(reports(folder))
            said = leave(**wave)
            tried = ran(folder, start)
            wrong += [f"{id}: tried: {said}, {len(tried)} effects, {len(wear.changes(file))} counted"] * (said["error"] is not None or len(tried) != 1 or tried[0][8] != 0 or bool(wear.changes(file)))
            desk.data["lights"]["stores"]["on"] = [id]
            for message, name, data in every:
                right, = ask(product, name, "write", data)[0]
                start, counted = len(reports(folder)), len(wear.changes(file))
                said, ours = leave(**message, store=True), ran(folder, start)
                many += 1
                bare = right[:8] + b"\0" + right[9:88] + bytes([right[88] ^ 1]) + right[89:]
                if said["error"] or ours != [right] or right[8] != 1 or bare in ours or len(wear.changes(file)) != counted + 1:
                    wrong.append(f"{id} {message}: {said}, sent {[r[:20].hex(' ') for r in ours]}, not {right[:20].hex(' ')}, {len(wear.changes(file)) - counted} counted")
                if len(wear.changes(file)) >= wear.MOST - 5:
                    wear._lock.acquire(), secrets.write(file, {}), wear._lock.release()
            start, counted = len(reports(folder)), len(wear.changes(file))
            leave(**every[-1][0], store=True)
            wrong += [f"{id}: the same was stored or counted again"] * (bool(ran(folder, start)) or len(wear.changes(file)) != counted)
            razer.SEEN = 1.
            start, begin = len(reports(folder)), time.monotonic()
            leave(**every[1][0], store=True)
            rows = lambda: [r for r in reports(folder, start) if r[6:8] == b"\x0f\3"]  # noqa: E731
            index = lambda: next(i for i, r in enumerate(reports(folder, start)) if r[6:8] == b"\x0f\2" and r[8])  # noqa: E731
            after = lambda: [r for r in reports(folder, start)[index():] if r[6:8] == b"\x0f\3"]  # noqa: E731
            until(.6, lambda: desk.draw(int(time.monotonic() * 30)))
            seen = len(after())
            until(5, lambda: desk.draw(int(time.monotonic() * 30)) or len(after()) >= (8 if product == 0x0287 else 1))
            wrong += [f"{id}: {seen} rows while it should be seen, then {len(after())} of {len(rows())} after {time.monotonic() - begin:.1f} s"] * (bool(seen) or {r[10] for r in after()} != set(range(8 if product == 0x0287 else 1)))
            right, = ask(product, *(lambda one: (one[1], "write", one[2]))(every[1]))[0]
            bare = right[:8] + b"\0" + right[9:88] + bytes([right[88] ^ 1]) + right[89:]
            for again in range(2):
                start = len(reports(folder))
                desk.hub.close()
                wrong += [f"{id}: at the end {[r[6:20].hex(' ') for r in ran(folder, start)]}, start {again}"] * (ran(folder, start) != [bare])
                desk = Desk(id)
                wrong += [f"{id}: forgotten: {desk.facts(id)['light']}"] * ({key: (desk.facts(id)["light"] or {}).get(key) for key in every[1][0]} != every[1][0])
            desk.hub.close()
            for nonsense in ({"effect": "wave"}, {"effect": "nothing", "option": 0, "colors": []}, {"effect": "static", "option": 0, "colors": [[1, 2, 900]]}, {"effect": ["static"]}, {"at": 5}):
                secrets.write(f"light-1532-{product:04x}.json", nonsense)
                start, desk = len(reports(folder)), Desk(id)
                told_ = desk.facts(id)["light"]
                desk.hub.close()
                end = ran(folder, start)
                wrong += [f"{id}: {nonsense} -> {told_}, {[r[6:14].hex() for r in end]}"] * (told_ is not None or [r[8:11] for r in end] != [bytes((0, 5 if product == 0x0287 else 0, 3))])
            for name, counts in ((file, wear.MOST), (year, 1000)):
                shutil.rmtree(secrets.folder(), ignore_errors=True)
                wear.changes(name, counts, period=wear.DAY * (365 if name == year else 1))
                start, desk = len(reports(folder)), Desk(id)
                said = leave(desk, **every[0][0], store=True)
                wrong += [f"{id}: after {counts}: {said}"] * (said["error"] != "used up" or any(r[8] for r in ran(folder, start)))
                desk.hub.close()
            stored = [r for r in reports(folder) if r[6] in (3, 0x0F) and r[7] < 0x80 and r[8] == 1 and r[6:8] != b"\x0f\2"]
            wrong += [f"{id}: another report that stores: {[r[:12].hex() for r in stored[:1]]}"] * bool(stored)
        finally:
            desk.hub.close()
            razer.SEEN = usual
        driver, error = razer.load(), ctypes.c_int()
        handle, start = driver.v4_open(str(folder / "node").encode(), ctypes.byref(error)), len(reports(folder))
        device = controls.Controls(driver, handle, product)
        codes = [driver.v4_store_effect(handle, *one) for one in ((-1, 0, 0, 0), (12, 0, 0, 0), (1, 1, 0, 0), (1, 0, 1 << 24, 0), (8, 5, 0, 0), *([(6, 1, 0, 0)] if product == 0x0C02 else ()))]
        first, second = driver.v4_store_effect(handle, 1, 0, 0xFF, 0), driver.v4_store_effect(handle, 1, 0, 0xFFFF, 0)
        begin = len(reports(folder))
        driver.v4_frame(handle, bytes(3 * device.abilities["effects"]["static"]["colors"] * (184 if product == 0x0287 else 1)), 552 if product == 0x0287 else 3)
        wrong += [f"{id}: the driver alone: {codes}, {first}, {second}, {begin - start} reports, a stored frame {any(r[8] for r in reports(folder, begin))}"] * (
            max(codes) >= 0 or first != 0 or second >= 0 or begin - start != 1 or any(r[8] for r in reports(folder, begin)) or len(reports(folder, begin)) < 2)
        driver.v4_release(handle), driver.v4_close(handle)
        shutil.rmtree(folder)
    check("light", not wrong, f"{many} effects stored, each as OpenRazer does; wrong: {wrong}")


def late():
    id, wrong = "1532:0287", []
    for ms, rate in ((30, 500), (400, 250)):
        shutil.rmtree(secrets.folder(), ignore_errors=True)
        folder = plug(0x0287, {})
        desk = Desk(id)
        try:
            (folder / "slow").write_text(str(ms))
            start = len(sent(folder))
            desk.ask(id, set="polling_rate", value=rate)
            told_, now, counted = desk.facts(id)["told"], desk.facts(id)["settings"]["polling_rate"], len(wear.changes("settings-1532-0287.json"))
            if ms == 30:
                time.sleep(1.2)
                ipc.leave("adjust", json.dumps({"device": id, "effect": "spectrum", "option": 0, "colors": [], "store": True}))
                Service.adjust(SimpleNamespace(hub=desk.hub, data=desk.data, note=ipc.collect))
                wrong += [f"stored in {ms} ms and not remembered"] * (not until(5, lambda: desk.draw(int(time.monotonic() * 30)) or desk.facts(id)["light"]))
        finally:
            desk.hub.close()
        writes = [report[8:10].hex() for report in sent(folder, start) if report[6:8] == b"\0\x40"]
        wrong += [f"{ms} ms: {told_}, says {now}, {len(writes)} writes {writes}, {counted} counted"] * (bool(told_["error"]) or now != rate or len(writes) != 1 or counted != 1)
        shutil.rmtree(folder)
    check("late", not wrong, f"wrong: {wrong}")


PARTS = {"smoke": smoke, "light": light, "late": late, "unlit": unlit, "lists": lists, "every": every, "noticed": noticed, "refused": refused, "told": told, "agreed": agreed, "wear": wears, "battery": battery, "blackwidow": blackwidow}
if __name__ == "__main__":
    if not SOURCE:
        sys.exit("Set OPENRAZER_SRC to a source checkout")
    ask = original(SOURCE, WORK)
    for part in sys.argv[1:] or PARTS:
        PARTS[part]()
    print("Razer settings check:", "FAIL" if failed else "PASS")
    sys.exit(bool(failed))
