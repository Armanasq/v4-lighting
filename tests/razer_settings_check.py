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
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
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

# {our name: (OpenRazer's file, class and command of the write)}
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
    interface = 3 if product == 0x0287 else MODELS[product]["protocol"]["interface"]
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


def theirs(ask, product, name, value=None, answer=()):
    """(reports, what it says) of OpenRazer for writing this value, or for reading what the device answers."""
    if value is None:
        got = ask(product, FILES[name][0], "read", bytes(answer).ljust(80, b"\0"))
        return got and (got[0], understood(name, got[1]))
    two = lambda *numbers: b"".join(number.to_bytes(2, "big") for number in numbers)  # noqa: E731
    data = (two(*value) if name == "dpi" else bytes([value[0]]) + two(*value[1:]) if name == "dpi_stages" else
            str(int(value / 100 * 255)).encode() if name == "low_battery" else str(value).encode())  # as its service counts percent
    return ask(product, FILES[name][0], "write", data)


def understood(name, text):
    """What a file of OpenRazer's says, in our words. Percent as its service makes them."""
    if name == "dpi_stages":
        return [text[0], *(int.from_bytes(text[i:i + 2], "big") for i in range(1, len(text), 2))]
    if name == "dpi":
        return [int(part) for part in text.split(b":")]
    return round(int(text) / 255 * 100) if name in ("battery", "low_battery") else int(text)


FULL = {"0405": [1, 3, 32, 3, 32], "0406": [1, 2, 3, 1, 1, 144, 1, 144, 0, 0, 2, 3, 32, 3, 32, 0, 0, 3, 6, 64, 6, 64], "0005": [1], "0703": [1, 44], "0701": [38],
        "0214": [1, 0], "0216": [1, 0], "0217": [1, 1], "0700": [0, 128], "0704": [0, 1]}  # as OpenRazer's comments show the answers
CHANGES = {"dpi": [1650, 900], "dpi_stages": [3, 400, 400, 1650, 900, 30000, 100, 5000, 5000], "polling_rate": 500, "sleep": 600, "low_battery": 20, "wheel_free": 1,
           "wheel_faster": 1, "wheel_smart": 0}


class Desk:
    """The hub with a light, and the part of the service that takes the messages of the window."""
    def __init__(self, *ids, agreed=True):
        self.data = {"lights": {"untried": {"on": list(ids)}, "stores": {"on": list(ids) if agreed else []}}}
        self.hub = hub.Hub(self.data["lights"], {"razer": razer.find})
        self.ids = set(ids)
        until(5, lambda: {device.id for device in self.hub.devices} == self.ids)

    def draw(self, step=1):
        self.hub.draw({device.id: bytes([step % 256]) * (3 * device.rows * device.columns) for device in self.hub.devices})

    def facts(self, id):
        return self.hub.facts().get(id) or {}

    def ask(self, id, seconds=8, **message):
        """Leave a message as the window does, and draw until it is answered. Returns what the window is told."""
        before = self.facts(id)
        ipc.leave("adjust", json.dumps({"device": id, **message}))
        Service.adjust(SimpleNamespace(hub=self.hub, data=self.data))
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
    ask = original(SOURCE, WORK)
    shutil.rmtree(secrets.folder(), ignore_errors=True)
    wrong = goes_through(ask, 0x00AB)
    counted = len(wear.changes("settings-1532-00ab.json"))
    check("smoke", not wrong and counted == len(CHANGES), f"{len(CHANGES)} settings changed and read back, {counted} counted; wrong: {wrong}")


PARTS = {"smoke": smoke}
if __name__ == "__main__":
    for part in sys.argv[1:] or PARTS:
        PARTS[part]()
    print("Razer settings check:", "FAIL" if failed else "PASS")
    sys.exit(bool(failed))
