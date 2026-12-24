#!/usr/bin/env python3
"""Smoke test: the real app, end to end, in four sections that run at the same time.

    OPENRAZER_SRC=/path/to/openrazer /usr/bin/python3 smoke_test.py

Lights go to the real OpenRazer daemon with OpenRazer's own fake device files, so the bytes
checked are the bytes the driver would get. It cannot show that LEDs light up. Every section
has a private folder, D-Bus, display and sound server: your settings, screen and speakers
are not touched. Needs python3-dbus, gi, numpy, tk, pyudev, daemonize, setproctitle, xvfb,
xdotool and pulseaudio. A section without its tools counts as FAIL, not as a pass.

Pass criteria, written before the first run. Known answers do not come from this repo:
devices
  frame     OpenRazer frame = rows*(3+3*cols): V4 is 8x23 -> 576 bytes, 1x1 pad -> 6 bytes
  ice       every LED on both devices is 00 6C B3 (27827 in profiles.json)
  dim       50% brightness -> 00 36 5A (108/2 and 179/2 rounded)
  config    red saved for Ice Blue reaches the LEDs
  sync      all LEDs equal; 6-color wheel in 11.0 s -> hue moves 360/11 = 32.7 deg/s, +-5%
  aurora    keys differ; pad follows key [3,7] (H in OpenRazer's own key map)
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
  edits     clicking a key, a motion and a pad mode ends up in profiles.json
  import    export then import gives back the same settings; a wrong file changes nothing
  drop      dark at rest; pressing H lights a ring centered on H
  second    opening the app twice leaves one window; --quit ends the window and the service
sound
  tone      a 1000 Hz tone on a private sound server reads as 1000 Hz +-1%, silence as none
"""
import colorsys, json, math, os, shutil, signal, struct, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("OPENRAZER_SRC", ""))
KBD, PAD = "0003:1532:0287.0001", "0003:1532:0C02.0001"
SECTIONS = ("devices", "recovery", "window", "sound")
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
    return {(d[r * 72], c): tuple(d[r * 72 + 3 + 3 * c:r * 72 + 6 + 3 * c]) for r in range(8) for c in range(23)}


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
    from openrazer_daemon.keyboard import KEY_MAPPING
    run("--select", "ice")
    wait(lit)
    check("frame", len(keys()) == 184, "keyboard 576 bytes, pad 6 bytes")
    check("ice", wait(lambda: all_are(ICE), 2), f"{set(keys().values())}, pad {pad()}")
    edit(lambda d: d.update(app={"brightness": 50}))
    check("dim", wait(lambda: all_are((0, 0x36, 0x5A)), 2), f"{set(keys().values())}")
    edit(lambda d: (d["ice"].update(colors=[0xFF0000]), d["app"].update(brightness=100)))
    check("config", wait(lambda: all_are((255, 0, 0)), 2), f"asked FF0000, LEDs got {set(keys().values())}")

    run("--select", "sync")
    time.sleep(.5)

    def hue():
        return colorsys.rgb_to_hsv(*(v / 255 for v in keys()[0, 0]))[0]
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
        follow.add(now[3, 7]), other.add(now[1, 3]), pads.append(pad())
        changes, last = changes + (now != last), now
    hit, control = (sum(p in seen for p in pads) / len(pads) for seen in (follow, other))
    distinct = len(set(keys().values()))
    check("aurora", KEY_MAPPING["H"] == (3, 7) and distinct > 90 and hit > .9 and control < .5,
          f"{distinct}/184 distinct, pad matches H {hit:.0%}, an unrelated key {control:.0%}")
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
    from v4 import gui, ipc, settings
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
    from v4.ipc import Live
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


def section(name):
    global TMP, APP
    TMP = Path(tempfile.mkdtemp(prefix=f"v4smoke-{name}-"))
    APP = TMP / "app"
    shutil.copytree(HERE, APP, ignore=shutil.ignore_patterns(".git", "__pycache__", "status.log*", "style.txt"))
    for folder in ("rt", "cfg"):
        (TMP / folder).mkdir(mode=0o700)
    os.environ.update(XDG_RUNTIME_DIR=str(TMP / "rt"), XDG_CONFIG_HOME=str(TMP / "cfg"), PYTHONDONTWRITEBYTECODE="1",
                      XDG_SESSION_TYPE="x11", PULSE_SERVER="unix:/nonexistent")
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


def main():
    if not (SRC / "pylib/openrazer/_fake_driver").is_dir():
        sys.exit("Set OPENRAZER_SRC to an OpenRazer source checkout that supports the BlackWidow V4.")
    # A bus that can't start services: otherwise it could launch the installed daemon on the real keyboard.
    bus = Path(tempfile.mkdtemp(prefix="v4smoke-")) / "bus.conf"
    bus.write_text('<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen><policy context="default">'
                   '<allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/>'
                   '</policy></busconfig>')
    running = [(name, subprocess.Popen(["dbus-run-session", f"--config-file={bus}", "--", sys.executable, __file__, name], text=True,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)) for name in SECTIONS]
    failed = []
    for name, process in running:
        print(f"{name}\n{process.communicate()[0]}")
        if process.returncode:
            failed.append(name)
    shutil.rmtree(bus.parent)
    print("Smoke test:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(section(sys.argv[1]) if len(sys.argv) > 1 else main())
