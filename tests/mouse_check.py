#!/usr/bin/env python3
"""Check the MSI M99 Pro from the look down to the mouse: service, hub, backend and root helper, with a simulated mouse.

    python3 tests/mouse_check.py          about 40 seconds; needs a C compiler

No real device is opened: the helper is built with tests/support/fake_mouse.h, and /sys is a folder of this check. pkexec
is left out. The helper and the bytes on the wire are checked by tests/native/mouse_check.sh.

Pass criteria, written before the first run. "Writes" are counted by the simulated mouse, not by the app:
 off       not switched on, or nobody has said which effect is steady: no light, and the helper is not started
 missing   the helper is not installed: NotReady that names setup-mouse.sh
 found     one light, named as /sys names it, release 3.06; no write
 look      Ice Blue gives 00 6c b3 (as in smoke_test.py) and the steady effect, with 2 writes; after a restart none more
 moving    another look in motion: 1 write for its color. Then 3 s each of: the motion going on, keys, another app in front with
           a rule, the key tester, "identify" and an idle computer give no write, while the light beside it does change
 dim       brightness from 100 to 50 in 10 steps: 1 write, the color is 00 36 5a
 dark      switched off on the desk: 1 write, effect 0, the color stays. Switched on again: 1 write
 released  all lights off and on again: no write
 options   color 123456 and effect "wave" at speed 1 arrive as 12 34 56 and as 04 01 ff, the effect that the real one had; with
           "wave" another look gives no write, as wave has its own colors
 limit     20 writes in an hour, then none; the light stays and says until when. After that hour it takes the newest color
 failed    a transfer fails: the light stays and says so, and the helper is not started again in the next 3 s
 gone      unplugged: gone from the app within 3 s. Plugged in again: back, no write
 effects   all effects, speeds and brightnesses pass the helper's own test, for both possible numbers of the steady effect. The
           defaults are those that MSI's and Ardor's tools send: 03 03 ff, 06 02 00, 09 ff 10, 0a ff 01
 access    setup-mouse.sh installs the program (0755) and a rule for just this program: active yes, inactive and any no.
           remove leaves only the folder of the count. Without root it refuses
"""

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as xml
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="v4mouse-"))
for name in ("DISPLAY", "WAYLAND_DISPLAY"):
    os.environ.pop(name, None)
os.environ.update(XDG_RUNTIME_DIR=str(TMP), XDG_CONFIG_HOME=str(TMP / "config"), XDG_CACHE_HOME=str(TMP / "cache"), FAKE_MOUSE=str(TMP / "mouse"), FAKE_NOW="0")
sys.path.insert(0, str(HERE))
from v4.core import ipc, looks, settings  # noqa: E402

settings.FOLDER = TMP / "app"  # before store.py takes it as its default
settings.FOLDER.mkdir()
from v4.core.scene import BLACKWIDOW_V4  # noqa: E402
from v4.devices import hub  # noqa: E402
from v4.devices.backends import msi_mouse  # noqa: E402
from v4.devices.base import Light, NotReady  # noqa: E402
from v4.service import loop  # noqa: E402

ID, ICE, STATE = "04d9:a31c", 0x006CB3, struct.Struct("<3s3s8s2x18i6s2xqi4x")
bad = []


def check(name, ok, detail=""):
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


# The simulated mouse

def mouse():
    values = STATE.unpack((TMP / "mouse").read_bytes())
    return {"color": values[0].hex(), "effect": values[1].hex(), "writes": values[3] + values[4], "transfers": values[6]}


def change_mouse(**fields):
    data = bytearray((TMP / "mouse").read_bytes())
    for name, value in fields.items():
        struct.pack_into("<i", data, 16 + 4 * {"writes0": 0, "writes1": 1, "transfers": 3, "slept": 7, "fail_from": 12, "fail_to": 13, "gone_from": 15}[name], value)
    (TMP / "mouse").write_bytes(data)


def new_mouse():
    (TMP / "ledger").unlink(missing_ok=True)
    (TMP / "mouse").write_bytes(bytes.fromhex("ff00ff0401ff").ljust(STATE.size, b"\0"))
    change_mouse(gone_from=-1, slept=1000000)


def plug(devnum):
    folder = TMP / "usb/1-8"
    folder.mkdir(parents=True)
    for name, text in (("idVendor", "04d9"), ("idProduct", "a31c"), ("busnum", "1"), ("devnum", devnum),
                       ("manufacturer", "E-Signal"), ("product", "USB Gaming Mouse")):
        (folder / name).write_text(f"{text}\n")


class Beside(Light):
    """An ordinary light, to see that the look does move."""
    device, seen = BLACKWIDOW_V4, set()

    def draw(self, frame):
        self.seen.add(frame)

    def release(self):
        pass


# The real service, one step after the other

def run(seconds, until=lambda: False):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not until():
        time.sleep(max(.001, min(service.step(), .05)))
    return until()


def edit(change):
    """In the file, as a text editor would: "lights" has no switch in the window yet."""
    data = json.loads((settings.FOLDER / "looks.json").read_text())
    change(data)
    (TMP / "new.json").write_text(json.dumps(data))
    (TMP / "new.json").replace(settings.FOLDER / "looks.json")


def writes(during):
    """How many writes the mouse got, until none came for 2 s."""
    before = mouse()["writes"]
    during()
    last, since = mouse()["writes"], time.monotonic()
    while time.monotonic() - since < 2:
        run(.2)
        if mouse()["writes"] != last:
            last, since = mouse()["writes"], time.monotonic()
    return last - before


def color(value, pattern="fixed", **more):
    def change(data):
        looks.find(data, "Test")["layers"] = [{"id": 1, "pattern": pattern, "colors": [value], **more}]
    return lambda: edit(change)


def option(**options):
    return lambda: edit(lambda data: data.update(lights={"msi_mouse": {"on": True, **options}}))


def state():
    return service.hub.lights().get(ID, {}).get("state") if service.hub else None


def build():
    subprocess.run(["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-include", HERE / "tests/support/fake_mouse.h",
                    f'-DDEVICES="{TMP}/usb"', f'-DLEDGER="{TMP}/ledger"', "-o", TMP / "helper", HERE / "v4/native/mouse_light.c"], check=True)


def finding():
    def asked(options):
        before = mouse()["transfers"]
        try:
            return len(msi_mouse.find(set(), options)), mouse()["transfers"] - before
        except NotReady as error:
            return str(error)
    steady, msi_mouse.STEADY = msi_mouse.STEADY, None
    unknown = asked({"on": True})
    msi_mouse.STEADY = 8
    check("off", unknown == asked({}) == asked({"on": 1}) == (0, 0), f"the steady effect in the code is {steady}")
    msi_mouse.HELPER = TMP / "nothing"
    check("missing", "setup-mouse.sh" in asked({"on": True}), asked({"on": True}))
    msi_mouse.HELPER = TMP / "helper"


def following():
    edit(lambda data: (looks.add(data, "Test", [{"pattern": "fixed", "colors": [ICE]}]), looks.show(data, "Test"),
                       data.update(lights={"msi_mouse": {"on": True}})))
    run(5, lambda: ID in (service.hub.lights() if service.hub else {}))
    light = (service.hub.lights().get(ID) or {}, service.hub.facts().get(ID) or {}, mouse()["writes"])
    check("found", light[0].get("name") == "E-Signal USB Gaming Mouse" and light[1].get("firmware") == "3.06" and light[2] == 0, f"{light}")
    first = writes(lambda: None)
    ice = mouse()
    service.release()
    again = writes(lambda: run(5, lambda: state()))
    check("look", first == 2 and (ice["color"], ice["effect"]) == ("006cb3", "08ff00") and again == 0 and state() == "Lit", f"{ice}, after a restart {again}")

    moved = writes(color(0xFF8000, "comets"))
    quiet = {}

    def still(name, during=lambda: None, after=lambda: None):
        Beside.seen = set()
        before = mouse()["writes"]
        during()
        run(3)
        quiet[name] = mouse()["writes"] - before, len(Beside.seen)
        after()
    still("motion")
    color(0xFF8000, "glow")()
    run(1)
    still("keys", lambda: ipc.Presses().send((3, 7)))
    color(0xFF8000, "comets")()
    edit(lambda data: (looks.add(data, "Other", [{"pattern": "wave", "colors": [255, 65280]}]), data["rules"].update(doom={"look": "Other"})))
    service.focus = lambda: "doom"
    still("rule", after=lambda: setattr(service, "focus", lambda: ""))
    ruled = service.app == "doom"
    run(.5)
    edit(lambda data: data["rules"].clear())
    tester = loop.keytest.testing
    loop.keytest.testing = lambda request, now: True
    loop.keytest.led_frame, frame = lambda request, now, *size: (bytes([int(now * 9) % 256]) * 8 * 23 * 3, (1, 2, 3)), loop.keytest.led_frame
    loop.spread, spread = lambda device, grid, pad: (grid * 2)[:device.rows * device.columns * 3], loop.spread
    try:
        still("tester")
    finally:
        loop.keytest.testing, loop.keytest.led_frame, loop.spread = tester, frame, spread
    still("identify", lambda: ipc.leave("identify", ID))
    edit(lambda data: data["app"].update(idle_minutes=1))
    service.idle = lambda: 100.
    still("idle", after=lambda: setattr(service, "idle", lambda: 0.))
    check("moving", moved == 1 and mouse()["color"] == "ff8000" and ruled and all(count == 0 for count, _ in quiet.values())
          and all(frames > 10 for name, (_, frames) in quiet.items() if name != "idle"), f"{moved} write; (writes, frames beside it) {quiet}")
    edit(lambda data: data["app"].update(idle_minutes=0))


def changing():
    writes(color(ICE))

    def slide():
        for level in range(95, 45, -5):
            edit(lambda data: data["app"].update(brightness=level))
            run(.1)
    count = writes(slide)
    check("dim", count == 1 and mouse()["color"] == "00365a", f"{count} write, {mouse()['color']}")
    edit(lambda data: data["app"].update(brightness=100))
    writes(lambda: None)

    def desk(on):
        entry = {"id": ID, "x": 0, "y": 0, "angle": 0, "on": on}
        return lambda: edit(lambda data: data["desk"].update(current="A", arrangements={"A": {"width": 1400, "depth": 700, "devices": [entry]}}))
    out = writes(desk(False)), mouse()
    back = writes(desk(True)), mouse()
    check("dark", out[0] == back[0] == 1 and (out[1]["color"], out[1]["effect"]) == ("006cb3", "000000") and back[1]["effect"] == "08ff00", f"{out}, {back}")

    def pause():
        edit(lambda data: data["showing"].update(off=True))
        run(1)
        edit(lambda data: data["showing"].update(off=False))
        run(5, lambda: state())
    count = writes(pause)
    check("released", count == 0 and state() == "Lit", f"{count} writes")

    writes(option(color=0x123456))
    mine = mouse()
    writes(option(effect="wave", speed=1))
    wave = mouse()
    count = writes(color(0xFF0000))
    check("options", mine["color"] == "123456" and wave["effect"] == "0401ff" and count == 0, f"{mine}, {wave}, then {count}")
    writes(option())


def limits():
    new_mouse()
    service.release()
    run(5, lambda: state())
    count = 0
    for number in range(1, 40):
        color(0x100000 + number)()
        if not run(2.5, lambda: mouse()["writes"] > count):
            break
        count = mouse()["writes"]
    limited = state()
    run(2)
    kept = mouse()["writes"]
    os.environ["FAKE_NOW"] = "3700"
    service.hub.ask(ID, lambda light: setattr(light, "rest", 0.))
    run(4, lambda: mouse()["writes"] > kept)
    run(1)
    now = mouse()
    check("limit", count == kept == 20 and "limit" in (limited or "") and now["color"] == f"{0x100000 + number:06x}" and state() == "Lit",
          f"{kept} writes, {limited!r}; an hour later {now['color']}")

    at = mouse()["transfers"]
    change_mouse(fail_from=at + 1, fail_to=at + 1000)
    color(0x00FF00)()
    run(4, lambda: "not take" in (state() or ""))
    said, at = state(), mouse()["transfers"]
    run(3)
    check("failed", "not take" in (said or "") and mouse()["transfers"] == at, f"{said!r}, then {mouse()['transfers'] - at} transfers")
    change_mouse(fail_from=0, fail_to=0)


def unplugging():
    new_mouse()
    service.release()
    writes(lambda: run(5, lambda: state()))
    shutil.rmtree(TMP / "usb/1-8")
    gone = run(3, lambda: not state())
    plug(11)
    before = mouse()["writes"]
    back = run(8, lambda: state())
    run(3)
    check("gone", gone and back and mouse()["writes"] == before, f"gone {gone}, back {bool(back)}, {mouse()['writes'] - before} writes")


def effects():
    count, wrong, real = 0, [], msi_mouse.STEADY
    for steady in (8, 1):
        msi_mouse.STEADY = steady
        for name in msi_mouse.numbers():
            for speed in range(5):
                for brightness in (0, 1, 128, 255):
                    new_mouse()
                    code = msi_mouse.coded(name, speed, brightness)
                    count += 1
                    if msi_mouse.ask("set", "123456", code)[0] or mouse()["effect"] != code:
                        wrong.append((steady, name, code))
        if msi_mouse.coded("steady") != f"{steady:02x}ff00" or len(msi_mouse.numbers()) != 12:
            wrong.append(steady)
    usual = [msi_mouse.coded(name) for name in ("neon", "trail", "yo-yo", "marbles")]
    msi_mouse.STEADY = real
    check("effects", not wrong and usual == ["0303ff", "060200", "09ff10", "0aff01"], f"{count} settings, wrong {wrong[:3]}, {usual}")


def access():
    script, folder = HERE / "v4/system/setup-mouse.sh", TMP / "root"

    def install(what, **more):
        return subprocess.run(["sh", script, *what], capture_output=True, text=True, env={**os.environ, **more})
    refused = install(["install"]).returncode if os.getuid() else 2
    unknown = install(["access"], DESTDIR=str(folder)).returncode
    done = install(["install"], DESTDIR=str(folder))
    files = sorted(f"/{path.relative_to(folder)}" for path in folder.rglob("*") if path.is_file())
    if done.returncode or len(files) != 2:
        return check("access", False, done.stderr + str(files))
    program, policy = folder / files[0][1:], xml.parse(folder / files[1][1:]).getroot()
    given = {item.tag: item.text for item in policy.find("action/defaults")}
    named = [(item.get("key"), item.text) for item in policy.iter("annotate")]
    ok = (refused == unknown == 2 and len(policy.findall("action")) == 1 and given == {"allow_any": "no", "allow_inactive": "no", "allow_active": "yes"}
          and named == [("org.freedesktop.policykit.exec.path", "/usr/local/libexec/v4-lighting/mouse-light")] and files[0] == COMMAND[-1] == named[0][1]
          and program.stat().st_mode & 0o7777 == 0o755 and b"/var/lib/v4-lighting/mouse\0" in program.read_bytes())
    install(["remove"], DESTDIR=str(folder))
    left = [path for path in folder.rglob("*") if path.is_file()]
    check("access", ok and not left and (folder / "var/lib/v4-lighting").is_dir(), f"{files}, {given}; after remove {left}")


COMMAND = msi_mouse.COMMAND
try:
    build()
    new_mouse()
    plug(10)
    msi_mouse.USB, msi_mouse.COMMAND, msi_mouse.STILL = TMP / "usb", [str(TMP / "helper")], .7  # real: 3 s
    access()
    effects()
    new_mouse()
    finding()
    hub._load = lambda: {"msi_mouse": msi_mouse.find, "beside": lambda known, options: [] if BLACKWIDOW_V4.id in known else [Beside()]}
    loop.Player.listen = lambda self, wanted: None  # the keys and the sound of this computer are not read
    loop.inputs.idle_reader = lambda: lambda: 0.
    service = loop.Service()
    try:
        following()
        changing()
        limits()
        unplugging()
    finally:
        service.release()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Mouse check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
sys.exit(bool(bad))
