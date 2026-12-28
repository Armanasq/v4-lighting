#!/usr/bin/env python3
"""Smoke test: the real service, drivers, setup and command line, end to end, in sections that run at the same time.

    OPENRAZER_SRC=/path/to/openrazer /usr/bin/python3 tests/smoke_test.py

Two ways to the lights are tested: the app's own driver against a simulated hidraw device, and
the real OpenRazer daemon with OpenRazer's fake device files. The bytes checked are the bytes the
devices would get. It cannot show that LEDs light up; tests/hardware/real_device.py does. Every section
has a private folder, D-Bus, display and sound server: your settings, screen and speakers
are not touched. The window has window_check.py. Needs python3-dbus, gi, numpy, pyudev, daemonize, setproctitle, xvfb
and pulseaudio. A section without its tools counts as FAIL, not as a pass.

Pass criteria, written before the first run. Known answers do not come from this repo:
driver
  bytes     every report is identical to the one OpenRazer's own C code builds
  guard     in the whole run, only version queries, frames and two effects leave the driver,
            always with storage 0, so the device's flash is never written
  places    H, Esc, A, `, Q, M6, M5 and M1 land on the lights where OpenRGB's layout has them
  refuse    a wrong product, a wrong interface or a device that rejects the query: no light command
  lights    Ice Blue through the service: 8 rows of 23 x 006CB3, then the frame effect; pad same
  quiet     a still picture is resent about once a second, not 30 times (5 to 20 reports/s)
  rate      Aurora reaches at least 25 frames/s
  replug    unplugged and plugged in again: the lights return within 8 s
  handback  --quit ends with the spectrum effect on both, not stored
detect
  usb       on this computer, exactly the devices that `lsusb` lists with an input interface are found
  facts     on this computer, each device's release, power and number of interfaces are what `lsusb -v`
            prints, and its number of mouse buttons is what the kernel's own parser found
  names     hand-written entries: a doubled maker name, a missing name, a Bluetooth mouse, a laptop
            touchpad (left out), two equal mice (both kept), an all-zero serial (not shown)
  windows   a hand-written PowerShell answer gives the right names, kinds and serial numbers
setup
  outcomes  password dialog: cancelled, refused, no dialog, failed, unknown system, needs replug,
            done; each gives its own message, and "done" is only said when it is true
  root      as root in a sandbox: installs, refreshes the package list once if needed, passes on
            apt's failure, refuses unknown jobs, writes and removes the rule
  rule      systemd's own udevadm: the light interfaces get access and no typing interface does
devices
  frame     OpenRazer frame = rows*(3+3*cols): V4 is 8x23 -> 576 bytes, 1x1 pad -> 6 bytes
  ice       every LED on both devices is 00 6C B3 (27827 in profiles.json)
  dim       50% brightness -> 00 36 5A (108/2 and 179/2 rounded)
  config    red saved for Ice Blue reaches the LEDs
  sync      all LEDs equal; 6-color wheel in 11.0 s -> hue moves 360/11 = 32.7 deg/s, +-5%
  aurora    keys differ; pad follows H, which the V4 has at row 3, column 8 (OpenRGB, razerdash)
  rate      at least 25 frames/s of the 30 asked for
  off       both devices get Spectrum and effect sync is restored within 2 s
recovery
  crash     the OpenRazer daemon is killed and started again: the lights return within 12 s
  sigterm   logging out (SIGTERM) restores effect sync and Spectrum
  badjson   looks.json broken while running: the last good colors stay
  startup   broken looks.json: starts, and keeps looks.broken.json
features (the real service, and windows of the classes Alpha and Beta. There is no window manager, so the test sets
_NET_ACTIVE_WINDOW and _NET_CLIENT_LIST on the root as one does)
  old       settings without the new keys keep every value; keys this version does not know survive
  damaged   of 8 profiles 7 are bad in 7 ways: those are named and dropped, the good one survives
  names     trimmed; refused: empty, 41 characters, two lines, a style key, next, off, next-profile,
            previous-profile, one that differs only in case. 40 characters is fine
  select    --select "NIGHT" lights the color of Night; an unknown name exits with 2, lists the looks and changes nothing
  cycle     next-profile and previous-profile step through the favorites only, and around the end
  rule      Alpha in front: its color. Left: the user's color. Meanwhile looks.json is not written
  manual    a look chosen while Alpha is in front wins, also the same look again and also after a
            service restart; the rule is back when Alpha comes to the front the next time
  restart   service killed with Alpha in front: the new one shows the rule and still knows the way back
  vanish    the window in front is destroyed but still named on the root: the service lives, user's color
  open      the apps with a window are Alpha and Beta, but not V4 Lighting; on Wayland it says why nobody can know
sound
  tone      a 1000 Hz tone on a private sound server reads as 1000 Hz +-1%, silence as none
"""
import colorsys, contextlib, json, math, os, shutil, signal, struct, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OPENRAZER_SRC", ""))
FEW = (os.cpu_count() or 1) < 8  # a build server: not all at once, and its speed says nothing about a user's computer
KBD, PAD = "0003:1532:0287.0001", "0003:1532:0C02.0001"
SECTIONS = ("driver", "detect", "setup", "devices", "recovery", "features", "sound")
ICE = (0, 0x6C, 0xB3)
results, processes = [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def wait(condition, seconds=8.):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(.02)
    return False


def spawn(*command, **options):
    process = subprocess.Popen([str(c) for c in command], **options)
    processes.append(process)
    return process


def app(*arguments, **options):
    return spawn(sys.executable, APP / "v4lighting.py", *arguments, **options)


def run(*arguments):
    subprocess.run([sys.executable, str(APP / "v4lighting.py"), *arguments], check=True, timeout=10, stdout=subprocess.DEVNULL)


def edit(change):
    """Edit looks.json the way a user's editor would."""
    data = json.loads((APP / "looks.json").read_text())
    change(data)
    (APP / "new.json").write_text(json.dumps(data))
    (APP / "new.json").replace(APP / "looks.json")


def start_daemon():
    log = open(TMP / "daemon.txt", "a")
    return spawn(sys.executable, SRC / "daemon/run_openrazer_daemon.py", "-F", "--as-root", "--run-dir", TMP / "run",
                 "--log-dir", TMP / "log", "--test-dir", TMP / "dev", "--config", SRC / "daemon/resources/razer.conf",
                 "--persistence", TMP / "persist", stdout=log, stderr=log)


def razer():
    sys.path[:0] = [str(SRC / "pylib"), str(SRC / "daemon")]
    os.environ["PYTHONPATH"] = os.pathsep.join([str(SRC / "pylib"), str(SRC / "daemon"), os.environ.get("PYTHONPATH", "")])
    from openrazer._fake_driver import FakeDevice
    from openrazer.client import DeviceManager
    for name in ("dev", "run", "log"):
        (TMP / name).mkdir()
    for spec in ("razerblackwidowv4", "razergoliathusextended"):
        FakeDevice(spec, tmp_dir=str(TMP / "dev"))
    daemon = start_daemon()

    def ready():
        try:
            return len(DeviceManager().devices) == 2
        except Exception:
            return False
    if not wait(ready, 15):
        sys.exit("FAIL  the OpenRazer daemon did not start\n" + (TMP / "daemon.txt").read_text()[-1500:])
    manager = DeviceManager()
    manager.sync_effects = True
    return daemon, manager


def read(device, size):
    path, data = TMP / "dev" / device / "matrix_custom_frame", b""
    for _ in range(4000):  # a file can be caught between truncate and write
        data = path.read_bytes()
        if len(data) == size:
            return data
        time.sleep(.0005)
    raise RuntimeError(f"{device}: {len(data)} bytes, expected {size}")


def keys():
    d = read(KBD, 576)
    return {(d[r * 72], c): tuple(d[r * 72 + 3 + 3 * c:r * 72 + 6 + 3 * c]) for r in range(8) for c in range(23)
            if c or r > 5}  # the V4 has no light in column 0 of its key rows


def pad():
    return tuple(read(PAD, 6)[3:])


def all_are(color):
    return set(keys().values()) == {color} and pad() == color


def clear():
    for device in (KBD, PAD):
        for name in ("matrix_custom_frame", "matrix_effect_spectrum"):
            (TMP / "dev" / device / name).write_bytes(b"")


def spectrum():
    return all((TMP / "dev" / d / "matrix_effect_spectrum").read_bytes() for d in (KBD, PAD))


def lit():
    return (TMP / "dev" / PAD / "matrix_custom_frame").stat().st_size == 6


def devices():
    _, manager = razer()
    run("--select", "ice")
    wait(lit)
    check("frame", len(keys()) == 178, "keyboard 576 bytes, pad 6 bytes")
    check("ice", wait(lambda: all_are(ICE), 2), f"{set(keys().values())}, pad {pad()}")
    edit(lambda d: d["app"].update(brightness=50))
    check("dim", wait(lambda: all_are((0, 0x36, 0x5A)), 2), f"{set(keys().values())}")
    edit(lambda d: (next(e for e in d["looks"] if e["original"] == "ice")["layers"][0].update(colors=[0xFF0000]),
                    d["app"].update(brightness=100)))
    check("config", wait(lambda: all_are((255, 0, 0)), 2), f"asked FF0000, LEDs got {set(keys().values())}")

    run("--select", "sync")
    time.sleep(.5)

    def hue():
        return colorsys.rgb_to_hsv(*(v / 255 for v in keys()[0, 1]))[0]
    uniform = len(set(keys().values())) == 1
    h0, t0 = hue(), time.monotonic()
    time.sleep(4)
    h1, t1 = hue(), time.monotonic()
    speed = (h1 - h0) % 1 * 360 / (t1 - t0)
    check("sync", uniform and abs(speed / (360 / 11) - 1) < .05, f"{speed:.1f} deg/s, expected 32.7")

    run("--select", "aurora")
    time.sleep(.5)
    follow, other, pads, changes, last = set(), set(), [], 0, None
    end = time.monotonic() + 4
    while time.monotonic() < end:
        now = keys()
        follow.add(now[3, 8]), other.add(now[1, 3]), pads.append(pad())
        changes, last = changes + (now != last), now
    hit, control = (sum(p in seen for p in pads) / len(pads) for seen in (follow, other))
    distinct = len(set(keys().values()))
    check("aurora", distinct > 90 and hit > .9 and control < .5,
          f"{distinct}/178 distinct, pad matches H {hit:.0%}, an unrelated key {control:.0%}")
    check("rate", changes / 4 >= (10 if FEW else 25), f"{changes / 4:.1f} frames/s")

    clear()
    run("--select", "off")
    check("off", wait(lambda: spectrum() and manager.sync_effects, 2), f"spectrum {spectrum()}, sync {manager.sync_effects}")


def recovery():
    daemon, manager = razer()
    (APP / "style.txt").write_text("ice")
    service = app("--service")
    wait(lit)
    wait(lambda: all_are(ICE))
    daemon.kill()
    daemon.wait()
    clear()
    time.sleep(1)
    alive = service.poll() is None
    start_daemon()
    t0 = time.monotonic()
    back = wait(lit, 12) and wait(lambda: all_are(ICE), 2)
    check("crash", alive and back, f"service survived={alive}, lights back={back} after {time.monotonic() - t0:.1f} s")

    good = (APP / "looks.json").read_text()
    (APP / "looks.json").write_text("{broken")
    time.sleep(.6)
    clear()
    check("badjson", wait(lit, 2) and all_are(ICE) and service.poll() is None, "still drawing 006CB3")

    from openrazer.client import DeviceManager
    manager = DeviceManager()
    off = not manager.sync_effects
    service.send_signal(signal.SIGTERM)
    service.wait(5)
    check("sigterm", off and manager.sync_effects and spectrum(), f"sync {off and 'off'} -> restored {manager.sync_effects}")

    clear()
    service = app("--service")
    drew = wait(lit)
    kept = (APP / "looks.broken.json").exists() and (APP / "looks.broken.json").read_text() == "{broken"
    check("startup", drew and kept and good != "{broken", f"drawing={drew}, broken file kept={kept}")


def display():
    r, w = os.pipe()
    spawn("Xvfb", "-displayfd", w, "-screen", "0", "1600x1100x24", "-dpi", "96", pass_fds=[w], stderr=subprocess.DEVNULL)
    os.environ["DISPLAY"] = ":" + os.read(r, 16).decode().strip()
    os.environ["XDG_SESSION_TYPE"] = "x11"


def fake_windows():
    """Returns window(name), which makes a window of that class, put(name, windows), which writes them on the root as a window manager
    does, and end(window)."""
    import ctypes
    x = ctypes.CDLL("libX11.so.6")
    x.XOpenDisplay.restype, x.XDefaultRootWindow.restype = ctypes.c_void_p, ctypes.c_ulong
    x.XInternAtom.restype = x.XCreateSimpleWindow.restype = ctypes.c_ulong
    display = ctypes.c_void_p(x.XOpenDisplay(None))
    root = ctypes.c_ulong(x.XDefaultRootWindow(display))

    def window(name):
        made = ctypes.c_ulong(x.XCreateSimpleWindow(display, root, 0, 0, 9, 9, 0, ctypes.c_ulong(0), ctypes.c_ulong(0)))
        x.XSetClassHint(display, made, (ctypes.c_char_p * 2)(name.lower().encode(), name.encode()))
        x.XMapWindow(display, made), x.XSync(display, False)
        return made.value

    def put(name, windows):
        atom = ctypes.c_ulong(x.XInternAtom(display, name.encode(), False))
        x.XChangeProperty(display, root, atom, ctypes.c_ulong(33), 32, 0, (ctypes.c_ulong * len(windows))(*windows), len(windows))
        x.XSync(display, False)
    return window, put, lambda one: (x.XDestroyWindow(display, ctypes.c_ulong(one)), x.XSync(display, False))


def features():
    display()
    sys.path.insert(0, str(APP))
    from v4.core import settings
    from v4.core.store import Store
    from v4.system import focus
    RED, GREEN, WHITE, BLUE = 0xFF0000, 0x00FF00, 0xFFFFFF, 0x006CB3

    raw = json.loads(json.dumps(settings.DEFAULTS))  # a file of a version before profiles, with changes
    raw["ember"]["seconds"], raw["aurora"]["pad"]["key"], raw["sync"]["colors"] = 2.2, [2, 5], [1, 2, 3]
    old, problems = settings.clean(raw)
    kept = all(old[k][key] == value for k in raw for key, value in raw[k].items())
    newer = {**raw, "later": {"a": [1]}, "ice": {**raw["ice"], "shine": 3}}
    again = settings.clean(settings.clean(newer)[0])[0]
    check("old", kept and not problems and old["profiles"] == [] and old["apps"] == {} and again["later"] == {"a": [1]}
          and again["ice"]["shine"] == 3, f"{len(raw)} groups unchanged={kept}")

    def look(name, color, style="ember", favorite=False):
        return {"name": name, "favorite": favorite, "style": style, "settings": {"seconds": 4.0, "colors": [color]}}
    bad = [{**look("Speed", RED), "settings": {"seconds": 900}}, look("nIGHT", RED), {**look("Lava", RED), "style": "lava"},
           {**look("List", RED), "style": []}, {"name": 5}, "text", look("Off", RED)]
    data, problems = settings.clean({**raw, "profiles": [look("Night", RED), *bad]})
    check("damaged", [p["name"] for p in data["profiles"]] == ["Night"] and len(problems) == 7, ", ".join(problems))

    def refused(name):
        try:
            return not settings.valid_name(name, {"night"})
        except ValueError:
            return True
    wrong = [n for n in ("", "  ", "a" * 41, "a\nb", "Ice", "next", "OFF", "next-profile", "Previous-Profile", "NIGHT ") if not refused(n)]
    check("names", not wrong and settings.valid_name("  x y ") == "x y" and not refused("W" * 40), f"wrongly accepted: {wrong}")

    # The service and the command line, judged by what the simulated mousepad gets.
    lights = fake_lights()

    def last():
        return next((int.from_bytes(r[13:16], "big") for r in reversed(reports(lights["pad"])) if r[6:8] == b"\x0f\3"), None)

    def shows(color, seconds=4.):
        return wait(lambda: last() == color, seconds)

    def stays(color, seconds=.4):
        return shows(color) and not wait(lambda: last() != color, seconds)

    def service():
        """Start the one service. It must be this process that draws, or a restart would test nothing."""
        (lights["pad"] / "sent").write_bytes(b"")
        process = app("--service")
        wait(lambda: last() is not None)
        if process.poll() is not None:
            raise RuntimeError("another service was running")
        return process

    def select(name):
        return subprocess.run([sys.executable, str(APP / "v4lighting.py"), "--select", name], capture_output=True, text=True, timeout=10)

    def saved():
        data = CONFIG.read_bytes()
        return json.loads(data), (data, CONFIG.stat().st_mtime_ns)
    CONFIG = APP / "looks.json"
    display()
    with Store().edit("Three looks") as data:
        ice = next(one for one in data["looks"] if one["original"] == "ice")
        for name, color, favorite in (("Night", RED, False), ("Day", GREEN, True), ("Snow", WHITE, True)):
            data["looks"].append({**ice, "name": name, "original": "", "favorite": favorite, "layers": [{**ice["layers"][0], "colors": [color]}]})
        data["showing"]["look"] = ice["name"]
    running = service()
    first = shows(BLUE, 12)
    named = select("NIGHT")
    night = shows(RED) and saved()[0]["showing"]["look"] == "Night" and named.stdout == "Night\n"
    before = saved()
    unknown = select("nothing")
    check("select", first and night and unknown.returncode == 2 and "Night" in unknown.stderr and "Day" in unknown.stderr and before == saved(),
          unknown.stderr.splitlines()[-1])
    seen = []
    for step in ("next", "next", "next", "previous", "previous"):
        seen.append(select(step + "-profile").stdout.strip())
    check("cycle", seen == ["Day", "Snow", "Day", "Snow", "Day"] and shows(GREEN), " ".join(seen))

    # Two windows, and focus moving between them.
    window, root_property, end = fake_windows()
    windows = {name: window(name) for name in ("Alpha", "Beta", focus.OWN)}
    root_property("_NET_CLIENT_LIST", list(windows.values()))

    def front(name):
        root_property("_NET_ACTIVE_WINDOW", [windows[name]])
    front("Beta")
    select("ice")
    edit(lambda d: d["rules"].update(alpha={"look": "Night"}))
    calm = stays(BLUE)
    before = saved()
    front("Alpha")
    there = stays(RED)
    front("Beta")
    back = stays(BLUE)
    check("rule", calm and there and back and before == saved(), f"before {calm}, in front {there}, left {back}, file untouched {before == saved()}")

    front("Alpha")
    shows(RED)
    select("ice")  # the look that is chosen already
    same = stays(BLUE)
    time.sleep(5)  # a service also trusts a choice of the last seconds; not tested here
    running.kill(), running.wait()
    running = service()
    after = stays(BLUE)
    front("Beta")
    time.sleep(.4)
    front("Alpha")
    check("manual", same and after and shows(RED), f"same look again {same}, after a restart {after}, next time the rule")

    running.kill(), running.wait()
    running = service()
    resumed = stays(RED)
    front("Beta")
    check("restart", resumed and stays(BLUE) and saved()[0]["showing"]["look"] == "Ice Blue", f"rule shown again {resumed}, then back")

    front("Alpha")
    shows(RED)
    seen = focus.watch()[1]()
    end(windows["Alpha"])
    gone = stays(BLUE)
    check("vanish", gone and running.poll() is None, f"service running={running.poll() is None}")
    os.environ["XDG_SESSION_TYPE"] = "wayland"
    try:
        said = focus.watch()
    except RuntimeError as error:
        said = str(error)
    check("open", seen == {"Alpha", "Beta"} and "Wayland does not let apps see" in said, f"{seen}; {said}")


def sound():
    server = "unix:" + str(TMP / "pulse")
    spawn("pulseaudio", "-n", "--daemonize=no", "--exit-idle-time=-1", "--load=module-null-sink",
          f"--load=module-native-protocol-unix socket={TMP / 'pulse'} auth-anonymous=1", stderr=subprocess.DEVNULL)
    os.environ["PULSE_SERVER"] = server
    wait((TMP / "pulse").exists)
    sys.path.insert(0, str(APP))
    from v4.core.ipc import Live
    live = Live()
    run("--select", "music")

    def peak():
        return (live.read() or {}).get("peak")
    silent = wait(lambda: peak() == 0, 20)
    tone = b"".join(struct.pack("<ff", *[.25 * math.sin(2 * math.pi * 1000 * i / 48000)] * 2) for i in range(48000 * 4))
    (TMP / "tone").write_bytes(tone)
    spawn("pacat", "--playback", "--format=float32le", "--rate=48000", "--channels=2", TMP / "tone")
    heard = wait(lambda: abs((peak() or 0) - 1000) < 10, 5)
    check("tone", silent and heard, f"silence read as none={silent}, tone read as {peak() or 0:.1f} Hz")


def detect():
    import re
    # This computer, read only and in a process of its own; the independent answer comes from lsusb.
    buses = {}
    bus = None
    for l in subprocess.run(["lsusb", "-t"], capture_output=True, text=True).stdout.splitlines():
        if "Bus " in l:
            bus = l.split("Bus ")[1].split(".")[0].zfill(3)
        elif "Class=Human Interface Device, Driver=usbhid" in l:
            buses[bus, l.split("Dev ")[1].split(",")[0].zfill(3)] = 1
    wanted = sorted(l.split("ID ")[1].split()[0] for l in subprocess.run(["lsusb"], capture_output=True, text=True).stdout.splitlines()
                    if (l.split()[1], l.split()[3].rstrip(":")) in buses)
    real = {k: v for k, v in os.environ.items() if k != "V4_HIDRAW"}
    code = "import sys; sys.path.insert(0, sys.argv[1]); from v4.devices import detect; print(*sorted(d.id for d in detect.search() if d.link == 'USB'))"
    got = subprocess.run([sys.executable, "-c", code, str(APP)], env=real, capture_output=True, text=True).stdout.split()
    check("usb", got == wanted, f"{len(got)} found, lsusb lists {len(wanted)}")
    # The kernel reads the same descriptors with its own parser: bits 0x110 to 0x117 of a KEY mask are mouse buttons.
    kernel = {}
    for block in Path("/proc/bus/input/devices").read_text().split("\n\n"):
        fields = dict(l[3:].split("=", 1) for l in block.splitlines() if l[:3] in ("P: ", "B: ") and "=" in l and l[3:6] in ("Phy", "KEY"))
        if fields.get("Phys", "").startswith("usb-") and "KEY" in fields:
            mask = int("".join(word.zfill(16) for word in fields["KEY"].split()), 16)
            port = fields["Phys"].split("/input")[0]
            kernel[port] = max(kernel.get(port, 0), bin(mask >> 0x110 & 0xFF).count("1"))
    code = """import json, re, sys; sys.path.insert(0, sys.argv[1]); from v4.devices import detect
print(json.dumps([[d.id, d.port, dict(d.facts)] for d in detect.search() if d.link == "USB"]))"""
    told = json.loads(subprocess.run([sys.executable, "-c", code, str(APP)], env=real, capture_output=True, text=True).stdout or "[]")
    wrong = []
    for number, port, facts in told:
        text = subprocess.run(["lsusb", "-v", "-d", number], capture_output=True, text=True).stdout
        value = {l.split()[0]: l.split(None, 1)[1] for l in text.splitlines() if len(l.split()) > 1}
        buttons = int((re.search(r"with (\d+) buttons", facts.get("Works as", "")) or [0, 0])[1])
        for ours, theirs in ((facts.get("Device release", "").lstrip("0"), value.get("bcdDevice")),
                             (facts.get("Power it may draw", "").replace(" ", ""), value.get("MaxPower")),
                             (facts.get("USB interfaces"), value.get("bNumInterfaces")), (buttons, kernel.get(port, 0))):
            if ours != theirs:
                wrong.append((number, ours, theirs))
    check("facts", len(told) == len(wanted) and not wrong, f"{len(told)} devices agree with lsusb and the kernel" if not wrong else str(wrong))

    sys.path.insert(0, str(APP))
    from v4.devices import detect as d

    def plug(node, bus, number, name, place, serial=""):
        folder = TMP / "hid" / node / "device"
        folder.mkdir(parents=True)
        (folder / "uevent").write_text(f"DRIVER=x\nHID_ID={bus}:0000{number[:4]}:0000{number[5:]}\nHID_NAME={name}\nHID_PHYS={place}\nHID_UNIQ={serial}\n")
    plug("hidraw20", "0003", "046D:C077", "Logitech Logitech USB Optical Mouse", "usb-a-1/input0", "0000000000")
    plug("hidraw21", "0003", "046D:C077", "Logitech Logitech USB Optical Mouse", "usb-a-2/input0", "A1B2C3D4")
    plug("hidraw22", "0005", "004C:0269", "Magic Mouse", "aa:bb:cc:dd:ee:ff", "11:22:33:44:55:66")
    plug("hidraw23", "0018", "04F3:3208", "ELAN0304:00 04F3:3208", "i2c-ELAN0304:00")
    plug("hidraw24", "0003", "1234:5678", "", "usb-a-3/input0")
    seen = [(x.name, x.kind, x.link, x.serial) for x in d.search() if x.id not in d.MODELS]
    known = sorted([("Logitech USB Optical Mouse", "Mouse", "USB", ""), ("Logitech USB Optical Mouse", "Mouse", "USB", "A1B2C3D4"),
                    ("Magic Mouse", "Mouse", "Bluetooth", ""), ("Unnamed device", "Other", "USB", "")])
    check("names", sorted(seen) == known, f"{len(seen)} devices" if sorted(seen) == known else str(seen))

    answer = json.dumps([
        {"id": r"USB\VID_1532&PID_0287\6&1A2B3C&0&6", "class": "USB", "name": "Razer BlackWidow V4"},
        {"id": r"USB\VID_1532&PID_0287&MI_02\7&99&0&0002", "class": "HIDClass", "name": "Razer BlackWidow V4"},
        {"id": r"HID\VID_1532&PID_0287&MI_00\8&1&0&0000", "class": "Keyboard", "name": None},
        {"id": r"USB\VID_046D&PID_C077\A1B2C3D4", "class": "USB", "name": "USB Optical Mouse"},
        {"id": r"HID\VID_046D&PID_C077\7&5&0&0000", "class": "Mouse", "name": None},
        {"id": r"USB\VID_5986&PID_116F\0001", "class": "Camera", "name": "HD Camera"}])
    seen = sorted((x.id, x.name, x.kind, x.serial) for x in d._windows(answer))
    check("windows", seen == [("046d:c077", "USB Optical Mouse", "Mouse", "A1B2C3D4"), ("1532:0287", "Razer BlackWidow V4", "Keyboard", "")], str(seen))


FAKE = {"keyboard": ("hidraw7", 0x0287, 3), "pad": ("hidraw3", 0x0C02, 0)}


def fake_lights(**changes):
    """Simulated devices for the app's own driver. Returns their folders."""
    subprocess.run(["cc", "-Wall", "-Werror", "-shared", "-fPIC", "-o", TMP / "fake.so", HERE / "tests/support/fake_hidraw.c", "-ldl"], check=True)
    folders = {}
    for name, (node, product, interface) in {**FAKE, **changes}.items():
        folder = folders[name] = TMP / "hid" / node
        (folder / "device").mkdir(parents=True)
        place = f"usb-0000:00:14.0-6/input{interface}"
        (folder / "device/uevent").write_text(f"HID_ID=0003:00001532:0000{product:04X}\nHID_PHYS={place}\n")
        (folder / "identity").write_text(f"1532 {product:04x} {place}")
        (folder / "node").touch(), (folder / "sent").touch()
    os.environ["LD_PRELOAD"] = str(TMP / "fake.so")
    return folders


def reports(folder):
    data = (folder / "sent").read_bytes()
    return [data[i:i + 90] for i in range(0, len(data), 90)]


def openrazer_reports(rows):
    """Build the same reports with OpenRazer's own source, compiled outside the kernel."""
    import re
    stub = TMP / "stub"
    source = (SRC / "driver/razercommon.c").read_text()
    copied = [re.search(rf"^{start}.*?^}}", source, re.M | re.S)[0] for start in
              (r"unsigned char razer_calculate_crc", r"struct razer_report get_razer_report")]
    header = (SRC / "driver/razercommon.h").read_text()
    header = "\n".join(l for l in header.splitlines() if not l.startswith("#include"))
    chroma = (SRC / "driver/razerchromacommon.c").read_text()
    chroma = "\n".join(l for l in chroma.splitlines() if not l.startswith("#include"))
    own = "\n".join(l for l in (SRC / "driver/razerchromacommon.h").read_text().splitlines() if not l.startswith("#include"))
    rgb = ",".join(str(b) for row in rows for b in row)
    stub.mkdir()
    (stub / "main.c").write_text(f"""
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint16_t __be16; typedef unsigned long ulong; typedef unsigned uint;
struct hid_device;
#define printk(...) 0
#define KERN_ALERT
#define KERN_WARNING
#define clamp(v, lo, hi) ((v) < (lo) ? (lo) : (v) > (hi) ? (hi) : (v))
#define clamp_u8(v, lo, hi) clamp(v, lo, hi)
{header}
{chr(10).join(copied)}
{own}
{chroma}
static unsigned char rgb[] = {{{rgb}}};
static void out(struct razer_report r, unsigned char id) {{
    r.transaction_id.id = id; r.crc = razer_calculate_crc(&r); fwrite(&r, 1, sizeof r, stdout); }}
int main(void) {{
    out(razer_chroma_standard_get_firmware_version(), 0xFF);
    out(razer_chroma_standard_get_firmware_version(), 0xFF);
    out(razer_chroma_standard_get_serial(), 0xFF);
    out(get_razer_report(0x00, 0x86, 0x02), 0xFF); /* razer_attr_read_kbd_layout */
    out(razer_chroma_extended_matrix_get_brightness(NOSTORE, BACKLIGHT_LED), 0x1F);
    out(razer_chroma_standard_get_led_state(NOSTORE, GAME_LED), 0xFF);
    out(razer_chroma_standard_get_led_state(NOSTORE, MACRO_LED), 0xFF);
    out(razer_chroma_standard_get_led_effect(NOSTORE, MACRO_LED), 0xFF);
    out(razer_chroma_misc_get_polling_rate2(), 0x1F);
    for (int i = 0; i < 8; i++) out(razer_chroma_extended_matrix_set_custom_frame(i, 0, 22, rgb + i * 69), 0x1F);
    out(razer_chroma_extended_matrix_effect_custom_frame(), 0x1F);
    out(razer_chroma_extended_matrix_effect_spectrum(NOSTORE, BACKLIGHT_LED), 0x1F);
    out(razer_chroma_standard_get_firmware_version(), 0x3F);
    out(razer_chroma_standard_get_firmware_version(), 0x3F);
    out(razer_chroma_standard_get_serial(), 0xFF);
    out(razer_chroma_extended_matrix_set_custom_frame(0, 0, 0, rgb + 3), 0x3F);
    out(razer_chroma_extended_matrix_effect_custom_frame(), 0x3F);
    out(razer_chroma_extended_matrix_effect_spectrum(NOSTORE, ZERO_LED), 0x3F);
}}""")
    subprocess.run(["cc", "-w", "-o", stub / "main", stub / "main.c"], check=True)
    data = subprocess.run([stub / "main"], check=True, capture_output=True).stdout
    return [data[i:i + 90] for i in range(0, len(data), 90)]


# Runs the driver directly in its own process, as LD_PRELOAD only counts from the start.
DIRECT = """
import sys, json; sys.path.insert(0, sys.argv[1])
from v4.devices.backends import razer
frame = bytes(sum(json.loads(sys.argv[2]), []))
try:
    lights = razer.find(set(), {})
except razer.NotReady as error:
    sys.exit(str(error))
for light in lights:
    light.draw(frame[:light.device.rows * light.device.columns * 3])
    light.release()
if len(lights) < 2:
    sys.exit("A device was left out")
"""


def driver():
    import random
    rng = random.Random(1)
    rows = [[rng.randrange(256) for _ in range(69)] for _ in range(8)]

    def direct():
        return subprocess.run([sys.executable, "-c", DIRECT, str(APP), json.dumps(rows)], capture_output=True, text=True)
    lights = fake_lights()
    result = direct()
    sent = reports(lights["keyboard"]) + reports(lights["pad"])
    wanted = openrazer_reports([[0, 0, 0] + row[:66] for row in rows[:6]] + rows[6:])
    check("bytes", result.returncode == 0 and sent == wanted,
          f"{len(sent)} reports, {sum(a == b for a, b in zip(sent, wanted))} of {len(wanted)} identical {result.stderr[-300:]}")

    # Hand-copied from OpenRGB's razer_blackwidow_v4_layout: where the V4 has these keys.
    from_table = """import sys; sys.path.insert(0, sys.argv[1])
from v4.core.layout import KEYS
from v4.devices.backends.razer import device_rows
for label, row, column, *_ in KEYS:
    frame = bytearray(8 * 23 * 3)
    frame[(row * 23 + column) * 3] = 1
    print(label, divmod(device_rows(bytes(frame)).index(1) // 3, 23), sep="|")"""
    table = subprocess.run([sys.executable, "-c", from_table, str(APP)], capture_output=True, text=True).stdout.splitlines()
    known = {"H": (3, 8), "Esc": (0, 2), "A": (3, 3), "`": (1, 2), "Q": (2, 3), "M6": (0, 1), "M5": (1, 1), "M1": (5, 1)}
    off = [f"{key}|{place}" for key, place in known.items() if f"{key}|{place}" not in table]
    check("places", len(table) == 110 and not off, f"{len(known)} keys where OpenRGB has them" if not off else f"wrong: {off}")

    refused = []
    keyboard = lights["keyboard"]
    for reason, prepare in (("product", lambda: (keyboard / "identity").write_text("1532 0221 usb-1/input3")),
                            ("interface", lambda: (keyboard / "identity").write_text("1532 0287 usb-1/input0")),
                            ("rejects", lambda: (keyboard / "mute").touch())):
        good = (keyboard / "identity").read_text()
        (keyboard / "sent").write_bytes(b"")
        prepare()
        failed = direct().returncode != 0
        refused.append((reason, failed and all(r[6:8] == b"\0\x81" for r in reports(keyboard)), len(reports(keyboard))))
        (keyboard / "identity").write_text(good)
        (keyboard / "mute").unlink(missing_ok=True)
    check("refuse", all(ok for _, ok, _ in refused), ", ".join(f"{r}: {n} queries, no writes" if ok else f"{r}: WROTE" for r, ok, n in refused))

    for folder in lights.values():
        (folder / "sent").write_bytes(b"")
    (APP / "style.txt").write_text("ice")
    app("--service")

    def picture():
        found = {r[10]: r[13:82] for r in reports(keyboard) if r[6:8] == b"\x0f\3"}
        return len(found) == 8 and all(
            found[r] == (bytes(3) if r < 6 else bytes(ICE)) + bytes(ICE) * 22 for r in found)
    shown = wait(picture, 12)
    wait(lambda: len(reports(keyboard)) >= 18, 2)  # the picture is whole before the last report has come
    first = [r[6:8] for r in reports(keyboard)][:18]
    order = first == [b"\0\x81", b"\0\x81", b"\0\x82", b"\0\x86", b"\x0f\x84", b"\3\x80", b"\3\x80", b"\3\x82", b"\0\xc0"] + [b"\x0f\3"] * 8 + [b"\x0f\2"]
    # Each light has a thread of its own, so the pad may be ready a moment after the keyboard.
    on_pad = wait(lambda: any(r[6:8] == b"\x0f\3" and r[13:16] == bytes(ICE) for r in reports(lights["pad"])), 5)
    check("lights", shown and order and on_pad, f"keyboard {shown}, order {order}, pad {on_pad}")
    before = len(reports(keyboard))
    time.sleep(3)
    still = (len(reports(keyboard)) - before) / 3
    check("quiet", 5 <= still <= 20, f"{still:.0f} reports/s for a still picture")

    run("--select", "aurora")
    time.sleep(.5)

    def frames():
        return sum(r[6:8] == b"\x0f\2" for r in reports(keyboard))
    before = frames()
    time.sleep(3)
    check("rate", (frames() - before) / 3 >= (10 if FEW else 25), f"{(frames() - before) / 3:.1f} frames/s")

    for folder in lights.values():
        (folder / "gone").touch()
    shutil.move(TMP / "hid", TMP / "unplugged")
    time.sleep(1.5)
    count = len(reports(TMP / "unplugged/hidraw7"))
    for name in FAKE.values():
        (TMP / "unplugged" / name[0] / "gone").unlink()
    shutil.move(TMP / "unplugged", TMP / "hid")
    check("replug", wait(lambda: len(reports(keyboard)) > count + 20, 8), "drawing again")

    run("--quit")
    wait(lambda: reports(keyboard)[-1][10] == 3, 3)
    ends = [reports(folder)[-1] for folder in lights.values()]
    check("handback", all(r[6:8] == b"\x0f\2" and r[8] == 0 and r[10] == 3 for r in ends), "spectrum, not stored")
    everything = [r for folder in lights.values() for r in reports(folder)]
    legal = [r for r in everything if (r[7] >= 0x80 and r[8] == 0) or (r[6:8] == b"\x0f\3" and r[8] == 0 and r[10] < 8)
             or (r[6:8] == b"\x0f\2" and r[8] == 0 and r[10] in (3, 8))]
    check("guard", len(everything) > 500 and len(legal) == len(everything), f"{len(legal)} of {len(everything)} reports are on the list")


def script(path, text):
    path.parent.mkdir(exist_ok=True)
    path.write_text("#!/bin/sh\n" + text)
    path.chmod(0o755)
    return path


def setup():
    lights = fake_lights()
    node = lights["keyboard"] / "node"
    node.chmod(0)
    sys.path.insert(0, str(APP))
    import io
    from v4.system import setup as s
    tools, path = TMP / "tools", os.environ["PATH"]
    sys.stdin = io.StringIO()

    def dialog(body):
        script(tools / "pkexec", body)
        os.environ["PATH"] = f"{tools}:{path}"
    wrong = []

    def expect(worked, words, jobs=("access",)):
        result = s.run(jobs)
        if result[0] != worked or words not in result[1]:
            wrong.append(f"wanted {worked} {words!r}, got {result}")
    for body, worked, words in (("exit 126", False, "Cancelled"), ("exit 127", False, "sudo sh "),
                                ("echo 'E: Unable to locate package x' >&2; echo 'V4: apt could not install x' >&2; exit 1",
                                 False, "Setup failed: apt could not install x"),
                                ("echo 'V4: Install the equivalent' >&2; exit 3", False, "not known"),
                                ("exit 0", False, "Unplug")):
        dialog(body)
        expect(worked, words)
    os.environ["PATH"] = str(TMP / "empty")
    expect(False, "no password dialog")
    dialog(f"chmod 600 '{node}'")
    expect(True, "Done")
    expect(True, "already")
    check("outcomes", not wrong, "; ".join(wrong) or "8 outcomes, each with its own message")

    # The root script itself, as root of a private namespace with stand-ins for apt and udevadm.
    log, box = TMP / "log.txt", TMP / "box"
    box.mkdir()
    script(box / "udevadm", f"echo udevadm $1 >> {log}")
    script(box / "apt-get", f'echo "apt $*" >> {log}\n[ -e {box}/offline ] && exit 100\n'
                            f'case "$*" in *update*) touch {box}/fresh;; *) [ -e {box}/fresh ] || exit 100;; esac')

    def root(*jobs):
        log.write_text("")
        inside = (f"mount --bind {box}/rules /etc/udev/rules.d && mount --bind {box}/udevadm /usr/bin/udevadm && "
                  f"mount --bind {box}/apt-get /usr/bin/apt-get && exec sh '{APP}/v4/system/setup-root.sh' \"$@\"")
        result = subprocess.run(["unshare", "-rm", "sh", "-c", inside, "sh", *jobs], capture_output=True, text=True)
        return result.returncode, log.read_text(), result.stderr
    (box / "rules").mkdir()
    rule = box / "rules/70-v4-lighting.rules"
    steps = {}
    code, did, _ = root("compiler")
    steps["installs"] = code == 0 and did.count("update") == 1 and did.count("install gcc libc6-dev") == 2
    code, did, _ = root("sound", "access")
    steps["one password for two jobs"] = code == 0 and "update" not in did and "pulseaudio-utils" in did and rule.exists()
    (box / "offline").touch()
    code, _, error = root("numpy")
    steps["passes on failure"] = code == 1 and "apt could not install python3-numpy" in error
    code, did, _ = root("access", "rm -rf /")
    steps["refuses unknown"] = code == 2 and did == ""
    text = rule.read_text()
    code, did, _ = root("remove-access")
    steps["removes"] = code == 0 and not rule.exists() and "trigger" in did
    check("root", all(steps.values()), ", ".join(f"{k} {'ok' if v else 'WRONG'}" for k, v in steps.items()))

    # Ask the real udev which interfaces of the connected devices the rule would open.
    rule.write_text(text)
    opened, closed = [], []
    for entry in sorted(Path("/sys/class/hidraw").glob("hidraw*")):
        about = (entry / "device/uevent").read_text()
        if "00000287" in about and "00001532" in about:
            shown = subprocess.run(["unshare", "-rm", "sh", "-c", f"mount --bind {box}/rules /etc/udev/rules.d; udevadm test /sys/class/hidraw/{entry.name} 2>&1"],
                                   capture_output=True, text=True).stdout
            place = about.split("HID_PHYS=")[1].split("\n")[0][-1]
            (opened if "uaccess" in [w for l in shown.splitlines() if "TAGS=" in l for w in l.split("=")[1].split(":")] else closed).append(place)
    if opened or closed:
        check("rule", sorted(opened) == ["3", "4"] and len(closed) == 3, f"keyboard interfaces opened {opened}, kept closed {closed}")
    else:
        print("SKIP  rule      no BlackWidow V4 is connected to this computer")


def _signal(groups, number):
    """Send a signal to process groups, or 0 to look. Forgets those that have ended, and returns the others."""
    for group in list(groups):
        try:
            os.killpg(group, number)
        except ProcessLookupError:
            groups.discard(group)
    return groups


@contextlib.contextmanager
def sections(script, names, most=None):
    """[(name, process)]: every section runs `script` in a process of its own, on a bus that can't start services. Otherwise
    it could launch the installed daemon on the real keyboard. When this ends, also by Ctrl+C or kill, all of them end.
    To be read in order. At most `most` run at the same time, or all: the others start while the ones before them are read."""
    bus = Path(tempfile.mkdtemp(prefix="v4bus-")) / "bus.conf"
    bus.write_text('<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen><policy context="default">'
                   '<allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/>'
                   '</policy></busconfig>')
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda *_: sys.exit("Interrupted"))
    running = []

    def started():
        for number in range(len(names)):
            for name in names[len(running):number + (most or len(names))]:  # a group each, to reach the bus even if dbus-run-session was killed
                running.append((name, subprocess.Popen(["dbus-run-session", f"--config-file={bus}", "--", sys.executable, script, name], text=True,
                                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
                                                       env={**os.environ, "V4_PRIVATE_BUS": "1", "TMPDIR": str(bus.parent)})))
            yield running[number]
    try:
        yield started()
    finally:
        groups = {process.pid for _, process in running}
        for number, seconds in ((signal.SIGTERM, 15), (signal.SIGKILL, 2)):  # section() cleans up after SIGTERM
            end = time.monotonic() + seconds
            _signal(groups, number)
            while _signal(groups, 0) and time.monotonic() < end:
                time.sleep(.05)
                for _, process in running:
                    process.poll()
        for folder in bus.parent.glob("*/dev/*"):  # of sections that were killed before they had cleaned up
            folder.chmod(0o700)
        shutil.rmtree(bus.parent, ignore_errors=True)


def section(name):
    global TMP, APP
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("Interrupted"))
    TMP = Path(tempfile.mkdtemp(prefix=f"v4smoke-{name}-"))
    APP = TMP / "app"
    shutil.copytree(HERE, APP, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.log*", "style.txt", "profiles.json",
                                                                "looks*.json", "history*.json", "backups", "pictures"))  # the app's defaults, not the user's
    for folder in ("rt", "cfg"):
        (TMP / folder).mkdir(mode=0o700)
    os.environ.update(XDG_RUNTIME_DIR=str(TMP / "rt"), XDG_CONFIG_HOME=str(TMP / "cfg"), PYTHONDONTWRITEBYTECODE="1",
                      XDG_SESSION_TYPE="x11", PULSE_SERVER="unix:/nonexistent", XDG_CACHE_HOME=str(TMP / "cache"),
                      V4_HIDRAW=str(TMP / "hid"))  # never the real devices
    os.environ.pop("DISPLAY", None)
    try:
        globals()[name]()
    finally:
        run("--quit")
        time.sleep(.5)
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                process.wait(10)
        log = APP / "status.log"
        if log.exists() and "Traceback" in log.read_text():
            check("log", False, log.read_text()[-1500:])
        for folder in (TMP / "dev").glob("*"):
            folder.chmod(0o700)  # FakeDevice makes it read-only
        shutil.rmtree(TMP)
    sys.exit(not results or not all(results))


def main(script=__file__, title="Smoke test", names=()):
    if not (SRC / "pylib/openrazer/_fake_driver").is_dir():
        sys.exit("Set OPENRAZER_SRC to an OpenRazer source checkout that supports the BlackWidow V4.")
    failed, limit = [], time.monotonic() + (240 if FEW else 60)
    with sections(script, names or SECTIONS, 2 if FEW else None) as running:
        for name, process in running:
            try:
                print(f"{name}\n{process.communicate(timeout=max(1, limit - time.monotonic()))[0]}")
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGTERM)
                print(f"{name}\nFAIL  no result in time\n{process.communicate()[0]}")
            if process.returncode:
                failed.append(name)
    print(f"{title}:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    return bool(failed)


if __name__ == "__main__":
    # Never a section by itself: on the user's own bus it could reach the installed daemon and the real keyboard.
    sys.exit(section(sys.argv[1]) if os.environ.get("V4_PRIVATE_BUS") else main(names=sys.argv[1:]))
