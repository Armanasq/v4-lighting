#!/usr/bin/env python3
"""Check that the app finds, gets, starts and stops OpenRGB as it should, with the real program.

    V4_OPENRGB_IMAGES=<new AppImage>,<old AppImage> /usr/bin/python3 tests/openrgb_check.py

The first image must be the one in v4/system/openrgb.py for this system (33 or 37 MB, the address is there); the second
stands for one that a user downloaded, such as 0.9. Nothing is downloaded. Everything runs in namespaces of its own,
where /dev and /sys have no devices, there is no network and no display. So OpenRGB can't find anything real, whatever
it tries. Needs a kernel that allows user namespaces, a C compiler and strace.

Pass criteria, written before the first run:
 jail      no hidraw, i2c or usb file is in /dev; that is checked first, and a miss ends the run
 off       switched off: nothing is started, no message
 missing   switched on without OpenRGB: a message with the setup job "openrgb"
 find      32 bit and not executable AppImages are not used. An installed one comes before an AppImage, that before the
           Flatpak, and the app's own copy is last
 job       setup.run(["openrgb"]) gets the real file from a local server, unpacks it and says 100%. A changed byte: refused
           and deleted. Without a network: said so. `missing()` never names OpenRGB
 start     message "starting", then within 30 s the device that OpenRGB simulates is there as a Light, and shows what is
           drawn: read back with a second connection
 local     the server listens on 127.0.0.1:6742 and nowhere else
 settings  our devices are off in the settings OpenRGB runs with, also after OpenRGB has written them again; the others are
           as the user set them; the user's own file is unchanged to the byte
 memory    a fake /dev/i2c-0 is there. With "memory" OpenRGB opens it (this proves that the test can see it), without it
           does not though it searches too, by strace. For both versions
 adopt     the app is killed: the next run knows the server as its own, and stops it
 stop      switched off: the server is gone. One that the user started is used and never stopped
 toggle    in a real Hub, off: the light is handed back before the server ends; on again at once: lit again within 15 s
 crash     the server is killed: a message, and it is not started again within the minute. When its port is still blocked
           after that, a message says so instead of starting one that can't work
 access    no lights and no rule: a message with the job "openrgb-access"; with a rule, one without a job
 exit      when the app ends, its server ends too
 left out  a light that OpenRGB names as the built-in keyboard or lights of the laptop is not taken
"""
import hashlib
import http.server
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
IMAGES = [Path(image).resolve() for image in os.environ.get("V4_OPENRGB_IMAGES", "").split(",") if image]
JAIL = """
mount -t tmpfs jail /mnt && mkdir /mnt/shm /mnt/pts || exit 1
for f in null zero urandom random; do touch /mnt/$f; mount --bind /dev/$f /mnt/$f || exit 1; done
mount --rbind /mnt /dev && mount -t tmpfs jail /sys && mount -t proc proc /proc && ip link set lo up || exit 1
exec "$@"
"""
if "V4_JAILED" not in os.environ:
    if len(IMAGES) != 2:
        sys.exit("NOT RUN: V4_OPENRGB_IMAGES must name two AppImages, see the top of this file")
    with tempfile.TemporaryDirectory(prefix="v4o") as home:
        env = {name: value for name, value in os.environ.items() if name not in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS")}
        env.update(V4_JAILED="1", HOME=home, XDG_RUNTIME_DIR=home + "/run", XDG_CACHE_HOME=home + "/cache", XDG_DATA_HOME=home + "/data",
                   XDG_CONFIG_HOME=home + "/config", TMPDIR=home + "/tmp", PATH=home + "/bin:/usr/bin:/bin")
        for name in ("run", "tmp", "bin"):
            os.mkdir(f"{home}/{name}", 0o700)
        sys.exit(subprocess.run(["unshare", "-rmn", "--pid", "--fork", "--kill-child", "sh", "-c", JAIL, "sh", sys.executable, "-B", __file__],
                                env=env, timeout=200).returncode)

found = [str(p) for p in Path("/dev").rglob("*")] + [str(p) for p in Path("/sys").iterdir()]
if any(word in " ".join(found) for word in ("hidraw", "i2c", "usb", "/sys/")):
    sys.exit(f"FAIL  jail: {found}")
print("PASS  jail      /dev has only", ", ".join(sorted(p[5:] for p in found)), flush=True)

sys.path.insert(0, str(HERE))
from v4.devices.backends import openrgb as backend  # noqa: E402
from v4.devices.base import NotReady  # noqa: E402
from v4.devices.hub import Hub  # noqa: E402
from v4.system import openrgb, setup  # noqa: E402

HOME, results = Path.home(), []
USERS = HOME / "config/OpenRGB/OpenRGB.json"
RULE = HOME / "a-rule"
openrgb.RULES = [RULE]
ON = {"on": True}
DEVICE = {"DeviceName": "Test Strip", "DeviceType": "ledstrip", "DeviceDescription": "d", "DeviceLocation": "nowhere", "DeviceVersion": "1",
          "DeviceSerial": "S1", "DeviceZones": [{"name": "Strip", "type": "linear", "leds_min": 5, "leds_max": 5, "leds_count": 5,
                                                 "matrix_height": 0, "matrix_width": 0}]}


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def find(options, seconds=0, known=frozenset()):
    """What the backend says: lights, or its NotReady. Waits for lights as long as it is starting."""
    until = time.monotonic() + seconds
    while True:
        try:
            result = backend.find(known, options)
        except NotReady as error:
            result = error
        if time.monotonic() >= until or not isinstance(result, NotReady) or "starting" not in str(result):
            return result
        time.sleep(.1)


def wait_lights(seconds=30):
    until, result = time.monotonic() + seconds, None
    while time.monotonic() < until:
        result = find(ON)
        if isinstance(result, list) and result:
            return result
        time.sleep(.2)
    return result


def listening():
    """Local addresses with an open TCP server, from the kernel."""
    lines = [line.split() for name in ("tcp", "tcp6") for line in Path("/proc/net", name).read_text().splitlines()[1:]]
    return {line[1] for line in lines if line[3] == "0A"}


def servers():
    return [p.name for p in Path("/proc").glob("[0-9]*") if (p / "cmdline").exists() and b"--server-port" in (p / "cmdline").read_bytes()
            and (p / "stat").read_text().rpartition(")")[2].split()[0] != "Z"]


def user_settings(**more):
    USERS.parent.mkdir(parents=True, exist_ok=True)
    USERS.write_text(json.dumps({"DebugDevices": {"CustomDevices": [DEVICE]}, "Theme": {"theme": "dark"},
                                 "Detectors": {"detectors": {"Razer Goliathus Extended": True, "SteelSeries Rival 3": False}}, **more}))


# off, missing, find
check("off", find({}) == [] and not servers())
nothing = find(ON)
check("missing", isinstance(nothing, NotReady) and nothing.fix == "openrgb" and not servers(), nothing)
apps = HOME / "Applications"
apps.mkdir()
for name, start, mode in (("OpenRGB_9_i386.AppImage", b"\x7fELF\1", 0o755), ("OpenRGB_8_x86_64.AppImage", b"\x7fELF\2", 0o644)):
    (apps / name).write_bytes(start)
    (apps / name).chmod(mode)
order = [openrgb.program()]
openrgb.FOLDER.mkdir(parents=True)
(openrgb.FOLDER / "AppRun").touch()
order.append(openrgb.program())
(HOME / "bin/flatpak").touch(0o755)
(HOME / ".local/share/flatpak/app" / openrgb.FLATPAK).mkdir(parents=True)
order.append(openrgb.program())
(apps / "OpenRGB_7_x86_64.AppImage").write_bytes(b"\x7fELF\2")
(apps / "OpenRGB_7_x86_64.AppImage").chmod(0o755)
order.append(openrgb.program())
(HOME / "bin/openrgb").touch(0o755)
order.append(openrgb.program())
check("find", [o and o[0] for o in order] == [None, "own copy", "Flatpak", "AppImage", "installed"] and order[3][1][0].endswith("_7_x86_64.AppImage"),
      [o and o[0] for o in order])
for path in (HOME / "bin/openrgb", HOME / "bin/flatpak", *apps.iterdir()):
    path.unlink()
shutil.rmtree(HOME / ".local/share/flatpak")
shutil.rmtree(openrgb.FOLDER)

# job
served = {"data": IMAGES[0].read_bytes()}


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        begin = int(self.headers.get("Range", "bytes=0-")[6:-1])
        self.send_response(206 if begin else 200)
        self.send_header("Content-Length", str(len(served["data"]) - begin))
        self.end_headers()
        self.wfile.write(served["data"][begin:])

    def log_message(self, *_):
        pass


_, version, address, digest, size = openrgb.copy()
check("image", hashlib.sha256(served["data"]).hexdigest() == digest and len(served["data"]) == size, f"the first image is {version}, as named in the app")
no_network = setup.run(["openrgb"])
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
openrgb.SOURCE = f"http://127.0.0.1:{server.server_port}/"
good, served["data"] = served["data"], served["data"][:-1] + bytes([served["data"][-1] ^ 1])
damaged = setup.run(["openrgb"])
left = [p.name for p in openrgb.DATA.glob("*")]
served["data"], percents = good, []
worked = setup.run(["openrgb"], percents.append)
server.shutdown()
server.server_close()
check("job", worked == (True, "Done") and percents[-1] == 100 and openrgb.program()[0] == "own copy" and not damaged[0] and "damaged" in damaged[1]
      and left == [] and not no_network[0] and "internet" in no_network[1] and not {"openrgb", "openrgb-access"} & set(setup.missing())
      and [p.name for p in openrgb.DATA.glob("*")] == ["openrgb"], f"{no_network[1][:60]} | {damaged[1]} | {worked}, {left}")

# access
RULE.touch()
find(ON, 30)
time.sleep(1)
with_rule = find(ON, 30)
RULE.unlink()
without = find(ON, 30)
check("access", with_rule.fix is None and "found no lights" in str(with_rule) and without.fix == "openrgb-access", f"{with_rule} | {without}")
check("local", listening() == {"0100007F:1A56"}, f"{listening()} (0100007F is 127.0.0.1, 1A56 is 6742)")
find({})
check("stop", not servers() and not openrgb.NOTE.exists() and find({}) == [])

# start, settings
user_settings()
before = USERS.read_bytes()
first = find(ON)
lights = wait_lights()
if not isinstance(lights, list) or not lights:
    sys.exit(f"FAIL  start     {lights!r}\n" + (HOME / "run/v4-lighting/openrgb.log").read_text(errors="replace")[-1500:])
light = lights[0]
frame = bytes(range(10, 25))
light.draw(frame)
time.sleep(.3)
seen = next(f for f in backend.Client("127.0.0.1", 6742).found if f.name == "Test Strip").colors
check("start", "starting" in str(first) and light.device.name == "Test Strip" and [c.to_bytes(4, "little")[:3] for c in seen]
      == [frame[i:i + 3] for i in range(0, 15, 3)], f"{first} | {light.device.name}, {[hex(c) for c in seen]}")
theirs = json.loads((openrgb.DATA / "openrgb-settings/OpenRGB.json").read_text())
names = theirs["Detectors"]["detectors"]
check("settings", len(names) > 1000 and not any(names[name] for name in openrgb.OURS) and names["SteelSeries Rival 3"] is False
      and names["SteelSeries Rival 310"] is True and theirs["Theme"] == {"theme": "dark"} and USERS.read_bytes() == before,
      f"{len(names)} names, written again by OpenRGB")

# left out
backend._client.found[0].id = "1038:113a"
backend._client.lights = 1
check("left out", backend.find(set(), ON) == [])

# crash
pid = openrgb.ours()
os.killpg(pid, signal.SIGKILL)
killed = time.monotonic()
time.sleep(.5)
crash = find(ON), find(ON)
check("crash", all(isinstance(c, NotReady) and "ended by itself" in str(c) and "<" not in str(c) for c in crash) and not servers(), crash[0])
openrgb.stop()
blocked = find(ON)
check("crash", "freed its port" in str(blocked) and not servers(), blocked)
time.sleep(max(0, killed + 61 - time.monotonic()))

# toggle
said = []
logging.getLogger().addHandler(type("Keep", (logging.Handler,), {"emit": lambda self, record: said.append(record.getMessage())})())
logging.getLogger().setLevel(logging.INFO)
hub, drawn = Hub({"openrgb": ON}, {"openrgb": backend.find}), []


def lit(wanted, seconds):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        hub.draw({device.id: bytes([len(drawn) % 256]) * 15 for device in hub.devices})
        drawn.append(1)
        time.sleep(.03)
        if bool(hub.devices) == wanted and (wanted or not servers()):
            return True
    return False


steps = [lit(True, 30)]
time.sleep(.5)
hub.options["openrgb"] = {}
steps.append(lit(False, 10))
hub.options["openrgb"] = ON
steps.append(lit(True, 15))
hub.options["openrgb"] = {}
steps.append(lit(False, 10))
hub.close()
check("toggle", all(steps) and not any("handed back" in line or "answer" in line for line in said), f"{steps} {said}")

# adopt and exit: the app in another process
code = f"import sys, time; sys.path.insert(0, {str(HERE)!r}); from v4.devices.backends import openrgb\ntry: openrgb.find(set(), {{'on': True}})\nexcept Exception as e: print(e, flush=True)\n"
app = subprocess.Popen([sys.executable, "-B", "-c", code + "time.sleep(60)"], stdout=subprocess.PIPE, text=True)
app.stdout.readline()
time.sleep(1)
app.kill()
app.wait()
orphan = servers()
known = openrgb.ours()
find({})
check("adopt", orphan and str(known) in orphan and not servers(), f"server {known} of a killed app")
ended = subprocess.run([sys.executable, "-B", "-c", code + "time.sleep(1)"], capture_output=True, text=True)
time.sleep(.2)
check("exit", "starting" in ended.stdout and not servers(), ended.stdout.strip() + ended.stderr.strip()[-200:])

# a server of the user
theirs = subprocess.Popen([str(openrgb.FOLDER / "AppRun"), "--server", "--server-host", "127.0.0.1", "--server-port", "6742", "--config", str(USERS.parent)],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
until = time.monotonic() + 20
while not listening() and time.monotonic() < until:
    time.sleep(.1)
used = wait_lights()
own = openrgb.ours()
find({})
openrgb.stop()
if backend._client:
    backend._client.socket.close()  # first, or the port stays blocked
    time.sleep(.2)
check("stop", isinstance(used, list) and used and own is None and theirs.poll() is None, "the server of the user was used and left running")
os.killpg(theirs.pid, signal.SIGKILL)
theirs.wait()

# memory: a fake bus, and both versions
Path("/dev/i2c-0").touch()
bus = Path("/sys/bus/i2c/devices/i2c-0")
bus.mkdir(parents=True)
(bus / "name").write_text("SMBus I801 adapter at 0000\n")
opened = {}
real = subprocess.Popen
for version, image in zip(("new", "old"), IMAGES):
    if version == "old":
        shutil.copy(image, apps / image.name)
        assert openrgb.program()[0] == "AppImage"
    for memory in (True, False):
        trace = HOME / f"trace-{version}-{memory}"
        subprocess.Popen = lambda command, **more: real(["strace", "-f", "-qq", "-e", "trace=open,openat", "-o", str(trace), *command], **more)
        find({"on": True, "memory": memory})
        subprocess.Popen = real
        until = time.monotonic() + 25
        while time.monotonic() < until and not (HOME / "run/v4-lighting/openrgb.log").read_text(errors="replace").count("Detecting") and "1A56" not in str(listening()):
            time.sleep(.1)
        time.sleep(4)
        openrgb.stop()
        text = trace.read_text(errors="replace")
        opened[version, "allowed" if memory else "guarded"] = sum('"/dev/i2c-0"' in line for line in text.splitlines()), '"/sys/bus/i2c/' in text  # it did search
check("memory", all(count == 0 if how == "guarded" else count > 0 for (_, how), (count, _) in opened.items()) and all(ran for _, ran in opened.values()),
      ", ".join(f"{v} {how}: opened {n} times" for (v, how), (n, _) in opened.items()))

print("OpenRGB check:", "PASS" if all(results) else "FAIL")
sys.exit(not all(results))
