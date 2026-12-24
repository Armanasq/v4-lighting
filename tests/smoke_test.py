#!/usr/bin/env python3
"""Smoke test: the real app, end to end, in six sections that run at the same time.

    OPENRAZER_SRC=/path/to/openrazer /usr/bin/python3 tests/smoke_test.py

Two ways to the lights are tested: the app's own driver against a simulated hidraw device, and
the real OpenRazer daemon with OpenRazer's fake device files. The bytes checked are the bytes the
devices would get. It cannot show that LEDs light up; tests/real_device.py does. Every section
has a private folder, D-Bus, display and sound server: your settings, screen and speakers
are not touched. Needs python3-dbus, gi, numpy, tk, pyudev, daemonize, setproctitle, xvfb,
xdotool and pulseaudio. A section without its tools counts as FAIL, not as a pass.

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
  names     hand-written entries: a doubled maker name, a missing name, a Bluetooth mouse, a laptop
            touchpad (left out), two equal mice (both kept), an all-zero serial (not shown)
  windows   a hand-written PowerShell answer gives the right names, kinds and serial numbers
  page      both devices with the serial and firmware the simulated devices answer with; an
            unsupported mouse is listed and not promised; nothing is cut off
  search    a device plugged in shows up as new after pressing "Search again", and leaves when
            unplugged; without permission the page offers "Allow access"
  private   no serial number in status.log or profiles.json
setup
  outcomes  password dialog: cancelled, refused, no dialog, failed, unknown system, needs replug,
            done; each gives its own message, and "done" is only said when it is true
  root      as root in a sandbox: installs, refreshes the package list once if needed, passes on
            apt's failure, refuses unknown jobs, writes and removes the rule
  rule      systemd's own udevadm: the light interfaces get access and no typing interface does
  upgrade   garbage or an older version's frame in shared memory does not stop the window, and
            an older service that still runs is replaced within 12 s
  banner    no permission: the window offers it, a cancel is explained, success connects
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
  badjson   profiles.json broken while running: the last good colors stay
  startup   broken profiles.json and no style.txt: starts, and keeps profiles.broken.json
window (no OpenRazer daemon on purpose)
  pages     every page and every Aurora option opens and nothing is cut off
  preview   Ice Blue shows as #006cb3 on every key, with "Preview only" in the status
  bright    dragging the brightness on a style page with a real mouse dims the live picture to the shown
            percentage within 1 s, without opening another page; Ctrl+Up and the wheel raise it again
  edits     clicking a key, a motion and a pad mode ends up in profiles.json
  import    export then import gives back the same settings; a wrong file changes nothing
  drop      dark at rest; pressing H lights a ring centered on H
  click     Water Drop: clicking H in the picture with a real mouse sends a ring from H through the real
            service, although no key was pressed; dragging from A to L presses all nine keys, each
            once; on Ice Blue a click names the key and its color instead
  login     a startup entry left by another program shows as off; switching it on replaces it with
            this app's, and switching it off removes it
  second    opening the app twice leaves one window; --quit ends the window and the service
sound
  tone      a 1000 Hz tone on a private sound server reads as 1000 Hz +-1%, silence as none
"""
import colorsys, json, math, os, shutil, signal, struct, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OPENRAZER_SRC", ""))
KBD, PAD = "0003:1532:0287.0001", "0003:1532:0C02.0001"
SECTIONS = ("driver", "detect", "setup", "devices", "recovery", "window", "sound")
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


def app(*arguments):
    return spawn(sys.executable, APP / "v4lighting.py", *arguments)


def run(*arguments):
    subprocess.run([sys.executable, str(APP / "v4lighting.py"), *arguments], check=True, timeout=10, stdout=subprocess.DEVNULL)


def edit(change):
    """Edit profiles.json the way a user's editor would."""
    data = json.loads((APP / "profiles.json").read_text())
    change(data)
    (APP / "new.json").write_text(json.dumps(data))
    (APP / "new.json").replace(APP / "profiles.json")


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
    edit(lambda d: d.update(app={"brightness": 50}))
    check("dim", wait(lambda: all_are((0, 0x36, 0x5A)), 2), f"{set(keys().values())}")
    edit(lambda d: (d["ice"].update(colors=[0xFF0000]), d["app"].update(brightness=100)))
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
    check("rate", changes / 4 >= 25, f"{changes / 4:.1f} frames/s")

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

    good = (APP / "profiles.json").read_text()
    (APP / "profiles.json").write_text("{broken")
    time.sleep(.6)
    clear()
    check("badjson", wait(lit, 2) and all_are(ICE) and service.poll() is None, "still drawing 006CB3")

    from openrazer.client import DeviceManager
    manager = DeviceManager()
    off = not manager.sync_effects
    service.send_signal(signal.SIGTERM)
    service.wait(5)
    check("sigterm", off and manager.sync_effects and spectrum(), f"sync {off and 'off'} -> restored {manager.sync_effects}")

    (APP / "style.txt").unlink()
    clear()
    service = app("--service")
    drew = wait(lit)
    kept = (APP / "profiles.broken.json").exists() and (APP / "profiles.broken.json").read_text() == "{broken"
    check("startup", drew and kept and good != "{broken", f"drawing={drew}, broken file kept={kept}")


def display():
    r, w = os.pipe()
    spawn("Xvfb", "-displayfd", w, "-screen", "0", "1600x1100x24", "-dpi", "96", pass_fds=[w], stderr=subprocess.DEVNULL)
    os.environ["DISPLAY"] = ":" + os.read(r, 16).decode().strip()
    os.environ["XDG_SESSION_TYPE"] = "x11"


def window():
    display()
    sys.path.insert(0, str(APP))
    import tkinter as tk
    from v4.core import ipc, settings
    from v4.ui import window as gui
    root = tk.Tk(className="V4-lighting")
    ui = gui.App(root)
    errors = []
    root.report_callback_exception = lambda *e: errors.append(repr(e[1]))

    def spin(condition=lambda: False, seconds=.25):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not condition():
            root.update()
            time.sleep(.01)
        return condition()

    def color(place):
        return ui.preview.itemcget(ui.keys[place], "fill")
    shots = os.environ.get("V4_SHOTS")

    def cut(name):
        spin()
        if shots:
            subprocess.run(["import", "-window", "root", f"{shots}/{name}.png"])
        need = sum(ui.body.grid_bbox(0, row)[3] for row in range(ui.body.grid_size()[1]))
        return [f"{name} needs {need} of {ui.body.winfo_height()}"] * (need > ui.body.winfo_height())
    clipped = []
    for page in (*settings.STYLES, "off"):
        ui.choose(page)
        clipped += cut(page)
    ui.show("settings")
    clipped += cut("settings")
    ui.choose("aurora")
    aurora = ui.data["aurora"]
    for mode in ("shared", "key", "solid", "cycle"):
        ui.change(aurora["pad"], mode=mode)
        clipped += cut("pad-" + mode)
    for flags in (dict(hold=True), dict(hold=False, independent=False), dict(constant=True)):
        ui.change(aurora, **flags)
        clipped += cut("motion-" + "-".join(flags))
    aurora["colors"] += [0x123456] * 30  # more than one page of swatches
    ui.show("aurora")
    clipped += cut("many-colors")
    check("pages", not clipped and not errors, "; ".join(clipped + errors) or "14 pages, nothing cut off")

    ui.choose("ice")
    blue = spin(lambda: all(color(k) == "#006cb3" for k in ui.keys), 5)
    check("preview", blue and "Preview only" in ui.status["text"], ui.status["text"])

    bar = ui.brightness
    def at(percent):
        x, y = bar.coords(percent)
        return str(bar.winfo_rootx() + x), str(bar.winfo_rooty() + y)
    subprocess.run(["xdotool", "mousemove", *at(100), "mousedown", "1"], check=True)
    spin(seconds=.1)
    subprocess.run(["xdotool", "mousemove", *at(50)], check=True)
    spin(seconds=.1)
    subprocess.run(["xdotool", "mouseup", "1"], check=True)
    spin(seconds=.1)
    shown = int(ui.percent["text"].rstrip("%"))
    expected = {"#%02x%02x%02x" % tuple(round(v * p / 100) for v in ICE) for p in (shown,)}
    dimmed = spin(lambda: {color(k) for k in ui.keys} == expected, 1)
    if shots:
        subprocess.run(["import", "-window", "root", f"{shots}/brightness.png"])
    subprocess.run(["xdotool", "click", "4"], check=True)
    wheel = spin(lambda: ui.percent["text"] == f"{shown + 5}%", 1)
    root.focus_force()
    for _ in range(6):
        subprocess.run(["xdotool", "key", "ctrl+Up"], check=True)
        spin(seconds=.05)
    full = spin(lambda: {color(k) for k in ui.keys} == {"#006cb3"} and ui.percent["text"] == "100%", 1)
    check("bright", 45 <= shown <= 55 and dimmed and wheel and full and ui.page == "ice",
          f"dragged to {shown}%, live {dimmed}, wheel {wheel}, keyboard {full}")

    def press(text):
        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)
        next(w for w in walk(ui.body) if isinstance(w, tk.Button) and w["text"] == text).invoke()
    ui.choose("aurora")
    press("Steps"), press("Follow key")
    x, y = ui.preview.coords(ui.legends[2, 2])  # the Q key
    ui.preview.event_generate("<Motion>", x=x, y=y), root.update()
    ui.preview.event_generate("<Button-1>", x=x, y=y)
    spin(seconds=.4)
    saved = json.loads((APP / "profiles.json").read_text())["aurora"]
    check("edits", saved["hold"] and not saved["constant"] and saved["pad"]["mode"] == "key" and saved["pad"]["key"] == [2, 2],
          f"hold {saved['hold']}, pad {saved['pad']['mode']} {saved['pad']['key']}")

    copy = TMP / "export.json"
    gui.filedialog.asksaveasfilename = lambda **_: str(copy)
    ui.export()
    before = json.loads(json.dumps(ui.data))
    ui.set(ui.data["ice"], "colors", [1])
    ui.import_from(copy)
    same = ui.data == before
    (TMP / "wrong.json").write_text('{"a": 1}')
    ui.import_from(TMP / "wrong.json")
    check("import", same and ui.data == before and "Could not" in ui.saved["text"], ui.saved["text"])

    entry = Path(os.environ["XDG_CONFIG_HOME"]) / "autostart/v4-lighting.desktop"
    entry.parent.mkdir(exist_ok=True)
    entry.write_text('[Desktop Entry]\nType=Application\nExec="/usr/bin/python3" "/home/x/aurora.py" --resume\n')
    ui.show("settings")
    press("Start at login: off")
    ours = entry.read_text()
    press("Start at login: on")
    check("login", f'{APP}/v4lighting.py' in ours and "--service" in ours and "aurora.py" not in ours and not entry.exists(),
          "replaced, then removed")

    ui.choose("drop")
    spin(seconds=.6)
    dark = all(color(k) == "#000000" for k in ui.keys)
    subprocess.run(["xdotool", "key", "h"], check=True)
    ring = spin(lambda: color((3, 7)) != "#000000", 2)
    spin(seconds=.25)
    glow = {k: sum(int(color(k)[i:i + 2], 16) for i in (1, 3, 5)) for k in ui.keys}
    row = {c: v for (r, c), v in glow.items() if r == 3 and v and c < 15}
    middle = sum(c * v for c, v in row.items()) / max(1, sum(row.values()))
    check("drop", dark and ring and abs(middle - 7) < 1, f"dark at rest={dark}, ring center column {middle:.1f}, H is 7")
    if shots:
        subprocess.run(["import", "-window", "root", f"{shots}/drop-ring.png"])

    def over(place):
        x, y = ui.preview.coords(ui.legends[place])
        return str(int(ui.preview.winfo_rootx() + x)), str(int(ui.preview.winfo_rooty() + y))
    spin(lambda: all(color(k) == "#000000" for k in ui.keys), 4)
    subprocess.run(["xdotool", "mousemove", *over((3, 7)), "click", "1"], check=True)
    ring = spin(lambda: color((3, 7)) != "#000000", 1)
    spin(seconds=.25)
    glow = {c: sum(int(color((3, c))[i:i + 2], 16) for i in (1, 3, 5)) for c in range(1, 15) if (3, c) in ui.keys}
    middle = sum(c * v for c, v in glow.items()) / max(1, sum(glow.values()))
    if shots:
        subprocess.run(["import", "-window", "root", f"{shots}/click-ring.png"])
    sent = []
    really = ui.presses.send
    ui.presses.send = lambda place: (sent.append(place), really(place))
    subprocess.run(["xdotool", "mousemove", *over((3, 2)), "mousedown", "1"], check=True)
    for column in range(2, 11):
        subprocess.run(["xdotool", "mousemove", *over((3, column))], check=True)
        spin(seconds=.03)
    subprocess.run(["xdotool", "mouseup", "1"], check=True)
    spin(seconds=.1)
    ui.choose("ice")
    spin(lambda: color((3, 7)) == "#006cb3", 2)
    subprocess.run(["xdotool", "mousemove", *over((3, 7)), "click", "1"], check=True)
    named = spin(lambda: ui.saved["text"].startswith("H: #006CB3"), 1)
    check("click", ring and abs(middle - 7) < 1 and sent[:9] == [(3, c) for c in range(2, 11)] and len(sent) == 10 and named,
          f"ring center column {middle:.1f}, H is 7; dragged over {len(sent) - named} keys; {ui.saved['text']}")
    ui.close()

    first = app()
    wait(lambda: subprocess.run(["xdotool", "search", "--name", "^V4 Lighting$"], capture_output=True).stdout, 6)
    second = app()
    code = second.wait(8)
    count = len(subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^V4 Lighting$"], capture_output=True).stdout.split())
    run("--quit")
    closed = wait(lambda: first.poll() is not None, 4)
    ended = wait(lambda: (lock := ipc.single_instance("Controller")) and (lock.close() or True), 4)
    check("second", code == 0 and count == 1 and closed and ended, f"windows {count}, window closed={closed}, service ended={ended}")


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
    silent = wait(lambda: peak() == 0, 8)
    tone = b"".join(struct.pack("<ff", *[.25 * math.sin(2 * math.pi * 1000 * i / 48000)] * 2) for i in range(48000 * 4))
    (TMP / "tone").write_bytes(tone)
    spawn("pacat", "--playback", "--format=float32le", "--rate=48000", "--channels=2", TMP / "tone")
    heard = wait(lambda: abs((peak() or 0) - 1000) < 10, 5)
    check("tone", silent and heard, f"silence read as none={silent}, tone read as {peak() or 0:.1f} Hz")


def detect():
    import tkinter as tk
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

    sys.path.insert(0, str(APP))
    lights = fake_lights()
    from v4.core import ipc
    from v4.devices import detect as d
    from v4.ui import window as gui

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

    for node in ("hidraw21", "hidraw22", "hidraw24"):
        shutil.rmtree(TMP / "hid" / node)
    for folder, name in ((lights["keyboard"], "Razer Razer BlackWidow V4"), (lights["pad"], "Razer Razer Goliathus Extended Chroma")):
        with open(folder / "device/uevent", "a") as file:
            file.write(f"HID_NAME={name}\n")
    display()
    root = tk.Tk(className="V4-lighting")
    errors = []
    root.report_callback_exception = lambda *e: errors.append(repr(e[1]))
    ui = gui.App(root)

    def words():
        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)
        return " | ".join(w["text"] for w in walk(ui.body) if isinstance(w, (tk.Label, tk.Button)))

    def spin(condition, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not condition():
            root.update()
            time.sleep(.01)
        return condition()

    def shot(name):
        root.update()
        if os.environ.get("V4_SHOTS"):
            subprocess.run(["import", "-window", "root", f"{os.environ['V4_SHOTS']}/{name}.png"])
        return sum(ui.body.grid_bbox(0, row)[3] for row in range(ui.body.grid_size()[1])) <= ui.body.winfo_height()
    ui.show("devices")
    listed = spin(lambda: all(text in words() for text in (
        "Razer BlackWidow V4", "Serial TESTKEYBOARD01", "Model RZ03-0469", "Serial TESTPAD02", "Model RZ02-0250", "Firmware 1.4",
        "Logitech USB Optical Mouse", "can't light it yet", "Lit by V4 Lighting", "3 found")), 8)
    fits = shot("devices")
    check("page", listed and fits, f"listed {listed}, fits {fits}" if listed and fits else words())

    ui.devices.look = lambda: None  # only the button may look now, so that the button is what is tested
    look = type(ui.devices).look
    plug("hidraw30", "0003", "1038:1234", "SteelSeries SteelSeries Rival", "usb-a-9/input0")
    spin(lambda: False, 2.5)
    unseen = "Rival" not in words()
    ui.devices.look = lambda: look(ui.devices)
    ui.devices.looked = time.monotonic() + 100  # and not the timer
    ui.devices.button.invoke()
    new = spin(lambda: "SteelSeries Rival" in words() and "New: SteelSeries Rival" in ui.saved["text"], 4)
    ui.devices.button.invoke()
    nothing = spin(lambda: "Nothing new" in ui.saved["text"], 4)
    shutil.rmtree(TMP / "hid/hidraw30")
    ui.devices.looked = 0
    gone = spin(lambda: "Rival" not in words(), 4)
    for i in range(6):  # more than one page
        plug(f"hidraw4{i}", "0003", f"1038:200{i}", f"Test Pad {i}", f"usb-b-{i}/input0")
    ui.devices.looked = 0
    paged = spin(lambda: "1 / 2" in words(), 4) and shot("devices-many")
    run("--quit")
    ipc.receive("close")
    (lights["keyboard"] / "node").chmod(0)
    denied = spin(lambda: "Allow access" in words() and "Needs permission" in words(), 14) and shot("devices-denied")
    check("search", unseen and new and nothing and gone and paged and denied and not errors,
          f"new {unseen and new}, nothing new {nothing}, unplugged {gone}, pages {paged}, permission {denied} {errors or ''}")
    (lights["keyboard"] / "node").chmod(0o600)
    ui.close()
    written = (APP / "status.log").read_text() + (APP / "profiles.json").read_text()
    check("private", "TESTKEYBOARD01" not in written and "TESTPAD02" not in written, "no serial number written to a file")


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
    shown = wait(picture, 5)
    first = [r[6:8] for r in reports(keyboard)][:12]
    order = first == [b"\0\x81", b"\0\x81", b"\0\x82"] + [b"\x0f\3"] * 8 + [b"\x0f\2"]
    on_pad = any(r[6:8] == b"\x0f\3" and r[13:16] == bytes(ICE) for r in reports(lights["pad"]))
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
    check("rate", (frames() - before) / 3 >= 25, f"{(frames() - before) / 3:.1f} frames/s")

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
    legal = [r for r in everything if r[6:8] in (b"\0\x81", b"\0\x82") or (r[6:8] == b"\x0f\3" and r[8] == 0 and r[10] < 8)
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
        check("rule", opened == ["3"] and len(closed) == 4, f"keyboard interfaces opened {opened}, kept closed {closed}")
    else:
        print("SKIP  rule      no BlackWidow V4 is connected to this computer")

    # The same from the window, with the service running against the simulated device.
    node.chmod(0)
    display()
    import tkinter as tk
    from v4.ui import window as gui
    dialog("exit 126")
    root_window = tk.Tk(className="V4-lighting")
    ui = gui.App(root_window)

    def spin(condition, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not condition():
            root_window.update()
            time.sleep(.01)
        return condition()
    offered = spin(lambda: ui.banner.winfo_ismapped() and ui.fix == "access", 8)
    if os.environ.get("V4_SHOTS"):
        subprocess.run(["import", "-window", "root", os.environ["V4_SHOTS"] + "/banner.png"])
    ui.fix_button.invoke()
    explained = spin(lambda: "Cancelled" in ui.fix_text["text"], 4)
    dialog(f"sleep .3; chmod 600 '{node}'")
    ui.fix_button.invoke()
    connected = spin(lambda: ui.status["text"].endswith("BlackWidow V4 + Goliathus Extended Chroma") and not ui.banner.winfo_ismapped(), 8)
    check("banner", offered and explained and connected, f"offered {offered}, cancel explained {explained}, connected {connected}: {ui.status['text']}")
    ui.close()

    # An older service: holds the lock, publishes frames of another version, and quits when asked.
    run("--quit")
    from v4.core import ipc
    wait(lambda: (lock := ipc.single_instance("Controller")) and (lock.close() or True), 4)
    old = spawn(sys.executable, "-c", f"""
import sys, time; sys.path.insert(0, {str(APP)!r})
from v4.core import ipc
lock, live = ipc.single_instance("Controller"), ipc.Live()
while not ipc.receive("quit"):
    for data in (b'{{"style": "ice"}}', b"[1, 2", b"7", bytes(range(1, 200))):
        live.memory[:len(data) + 1] = data + bytes(1)
        time.sleep(.02)
""")
    time.sleep(.5)
    ipc.receive("close")  # left over from --quit, as no window was open
    crashed = []
    root_window = tk.Tk(className="V4-lighting")
    root_window.report_callback_exception = lambda *e: crashed.append(repr(e[1]))
    try:
        ui = gui.App(root_window)
        replaced = spin(lambda: ui.status["text"].endswith("BlackWidow V4 + Goliathus Extended Chroma"), 12)
        ui.close()
    except Exception as error:
        replaced = crashed.append(repr(error))
    check("upgrade", replaced and not crashed and old.poll() is not None, f"replaced {replaced}, errors {crashed}")


def section(name):
    global TMP, APP
    TMP = Path(tempfile.mkdtemp(prefix=f"v4smoke-{name}-"))
    APP = TMP / "app"
    shutil.copytree(HERE, APP, ignore=shutil.ignore_patterns(".git", "__pycache__", "status.log*", "style.txt",
                                                                "profiles.json"))  # the app's defaults, not the user's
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


def main(script=__file__, title="Smoke test"):
    if not (SRC / "pylib/openrazer/_fake_driver").is_dir():
        sys.exit("Set OPENRAZER_SRC to an OpenRazer source checkout that supports the BlackWidow V4.")
    # A bus that can't start services: otherwise it could launch the installed daemon on the real keyboard.
    bus = Path(tempfile.mkdtemp(prefix="v4smoke-")) / "bus.conf"
    bus.write_text('<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen><policy context="default">'
                   '<allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/>'
                   '</policy></busconfig>')
    running = [(name, subprocess.Popen(["dbus-run-session", f"--config-file={bus}", "--", sys.executable, script, name], text=True,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)) for name in SECTIONS]
    failed, limit = [], time.monotonic() + 60
    for name, process in running:
        try:
            print(f"{name}\n{process.communicate(timeout=max(1, limit - time.monotonic()))[0]}")
        except subprocess.TimeoutExpired:
            process.terminate()
            print(f"{name}\nFAIL  no result in time\n{process.communicate()[0]}")
        if process.returncode:
            failed.append(name)
    shutil.rmtree(bus.parent)
    print(f"{title}:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(section(sys.argv[1]) if len(sys.argv) > 1 else main())
