#!/usr/bin/env python3
"""Smoke test for "Aurora Linux.py": the real script, OpenRazer daemon and client.

Only the kernel driver is replaced, by OpenRazer's own fake device files, so the bytes
checked here are the bytes the driver would get. It cannot show that LEDs light up.
Uses a private D-Bus and temporary folders. No root, no GNOME or home folder changes.

    OPENRAZER_SRC=/path/to/openrazer /usr/bin/python3 smoke_test.py
    (needs dbus, gi, numpy, pyudev, daemonize and setproctitle for that Python)

Pass criteria, written before the first run. Known answers do not come from this repo:
 1 frame   OpenRazer frame = rows*(3+3*cols): V4 is 8x23 -> 576 bytes, 1x1 pad -> 6 bytes
 2 ice     every LED on both devices is 00 6C B3 (27827 in profiles.json)
 3 sync    all LEDs equal; 6-color wheel in 11.0 s -> hue moves 360/11 = 32.7 deg/s, +-5%
 4 aurora  keys differ; pad follows key [3,7] (H in OpenRazer's own key map)
 5 rate    at least 25 frames/s (the player asks for 30)
 6 select  a second launch switches the running player; --cycle goes ember -> ice
 7 stop    player exits 0 within 2 s, both devices get Spectrum, effect sync is restored
 8 config  a changed ice color in profiles.json reaches the LEDs (README: "saved colors
           and settings are in profiles.json")
 9 sigterm logout (SIGTERM) also restores effect sync
10 badjson a broken profiles.json gives a message, not a traceback
"""
import colorsys, json, os, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("OPENRAZER_SRC", ""))
KBD, PAD = "0003:1532:0287.0001", "0003:1532:0C02.0001"
results = []


def check(name, ok, detail):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def wait(condition, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(.02)
    return False


def main():
    tmp = Path(tempfile.mkdtemp(prefix="v4smoke-"))
    for name in ("dev", "run", "log", "cfg", "rt", "app"):
        (tmp / name).mkdir(mode=0o700)
    app = tmp / "app" / "Aurora Linux.py"
    shutil.copy(HERE / app.name, app)
    saved = json.loads((HERE / "profiles.json").read_text())
    config = app.with_name("profiles.json")
    config.write_text(json.dumps(saved))
    os.environ.update(XDG_CONFIG_HOME=str(tmp / "cfg"), XDG_RUNTIME_DIR=str(tmp / "rt"))
    from openrazer._fake_driver import FakeDevice
    for spec in ("razerblackwidowv4", "razergoliathusextended"):
        FakeDevice(spec, tmp_dir=str(tmp / "dev"))
    python = [sys.executable]
    log = open(tmp / "log" / "daemon.txt", "w")
    daemon = subprocess.Popen(python + [str(SRC / "daemon/run_openrazer_daemon.py"), "-F", "--as-root",
        "--run-dir", str(tmp / "run"), "--log-dir", str(tmp / "log"), "--test-dir", str(tmp / "dev"),
        "--config", str(SRC / "daemon/resources/razer.conf"), "--persistence", str(tmp / "persist")],
        stdout=log, stderr=log)
    players = []

    def start(*args):
        p = subprocess.Popen(python + [str(app), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        players.append(p)
        return p

    def read(device, size):
        # A file can be caught between truncate and write, so wait for a full frame.
        path, data = tmp / "dev" / device / "matrix_custom_frame", b""
        for _ in range(500):
            data = path.read_bytes()
            if len(data) == size:
                return data
            time.sleep(.0005)
        raise RuntimeError(f"{device}: {len(data)} bytes, expected {size}")

    def keys():
        d = read(KBD, 576)
        return {(d[r*72], c): tuple(d[r*72+3+3*c:r*72+6+3*c]) for r in range(8) for c in range(23)}

    def pad():
        return tuple(read(PAD, 6)[3:])

    def clear():
        for device in (KBD, PAD):
            for name in ("matrix_custom_frame", "matrix_effect_spectrum"):
                (tmp / "dev" / device / name).write_bytes(b"")

    def drawing():
        return (tmp / "dev" / PAD / "matrix_custom_frame").stat().st_size == 6

    try:
        from openrazer.client import DeviceManager
        from openrazer_daemon.keyboard import KEY_MAPPING

        def ready():
            try:
                return len(DeviceManager().devices) == 2
            except Exception:
                return False
        if not wait(ready, 15):
            sys.exit("FAIL  the daemon did not report two devices\n" + (tmp / "log/daemon.txt").read_text()[-2000:])
        manager = DeviceManager()
        print("devices  ", [d.name for d in manager.devices])
        manager.sync_effects = True

        player = start("--profile", "ice")
        wait(drawing)
        frame = keys()
        check("frame", len(frame) == 184, "keyboard 576 bytes, pad 6 bytes")
        check("ice", set(frame.values()) == {(0, 0x6C, 0xB3)} and pad() == (0, 0x6C, 0xB3), f"{set(frame.values())} pad {pad()}")

        second = start("--profile", "sync")
        code = second.wait(5)
        wait(lambda: keys()[0, 0] != (0, 0x6C, 0xB3))
        switched = code == 0 and player.poll() is None

        def hue():
            return colorsys.rgb_to_hsv(*(v/255 for v in keys()[0, 0]))[0]
        uniform = len(set(keys().values())) == 1
        h0, t0 = hue(), time.monotonic()
        time.sleep(4)
        h1, t1 = hue(), time.monotonic()
        speed = (h1-h0) % 1 * 360 / (t1-t0)
        check("sync", uniform and abs(speed/(360/11)-1) < .05, f"uniform={uniform}, {speed:.1f} deg/s, expected 32.7")

        start("--profile", "aurora").wait(5)
        time.sleep(.5)
        follow, other, pads, times, last = set(), set(), [], 0, None
        end = time.monotonic() + 4
        while time.monotonic() < end:
            k = keys()
            follow.add(k[3, 7]); other.add(k[1, 3]); pads.append(pad())
            now = read(KBD, 576)
            times += now != last
            last = now
        hit = sum(p in follow for p in pads)/len(pads)
        control = sum(p in other for p in pads)/len(pads)
        distinct = len(set(keys().values()))
        check("aurora", KEY_MAPPING["H"] == (3, 7) and distinct > 90 and hit > .9 and control < .5,
              f"{distinct}/184 distinct, pad matches H {hit:.0%}, unrelated key {control:.0%}, H at {KEY_MAPPING['H']}")
        check("rate", times/4 >= 25, f"{times/4:.1f} frames/s")

        start("--profile", "ember").wait(5)
        start("--cycle").wait(5)
        cycled = wait(lambda: set(keys().values()) == {(0, 0x6C, 0xB3)}, 3)
        check("select", switched and cycled, f"second launch={switched}, cycle ember->ice={cycled}")

        clear()
        t0 = time.monotonic()
        start("--stop").wait(5)
        code = player.wait(5)
        took = time.monotonic()-t0
        spectrum = [(tmp / "dev" / d / "matrix_effect_spectrum").read_bytes() for d in (KBD, PAD)]
        check("stop", code == 0 and took < 2 and all(spectrum) and manager.sync_effects,
              f"exit {code} in {took:.2f}s, spectrum {spectrum}, sync restored={manager.sync_effects}")

        changed = json.loads(json.dumps(saved))
        changed["ice"]["colors"] = [0xFF0000]
        config.write_text(json.dumps(changed))
        clear()
        player = start("--profile", "ice")
        wait(drawing)
        got = keys()[0, 0]
        check("config", got == (255, 0, 0), f"asked FF0000, LED got {bytes(got).hex().upper()}")

        player.send_signal(signal.SIGTERM)
        player.wait(5)
        check("sigterm", manager.sync_effects, f"sync restored={manager.sync_effects}")
        manager.sync_effects = True

        config.write_text("{broken")
        out = start("--profile", "aurora").communicate(timeout=8)[0]
        check("badjson", "Traceback" not in out, out.strip().splitlines()[-1])
    finally:
        for p in players + [daemon]:
            if p.poll() is None:
                p.terminate()
                p.wait(10)
        errors = [l for l in (tmp / "log/daemon.txt").read_text().splitlines() if "ERROR" in l or "Traceback" in l or "WARN" in l.upper()]
        print(f"daemon warnings/errors: {len(errors)}", *errors[:8], sep="\n  ")
        for device in (KBD, PAD):
            (tmp / "dev" / device).chmod(0o700)  # FakeDevice makes it read-only
        shutil.rmtree(tmp)
    print(f"\nSmoke test: {'PASS' if all(results) else 'FAIL'} ({sum(results)}/{len(results)})")
    return not all(results)


if __name__ == "__main__":
    if not (SRC / "pylib/openrazer/_fake_driver").is_dir():
        sys.exit("Set OPENRAZER_SRC to an OpenRazer source checkout that supports the BlackWidow V4.")
    if "V4_SMOKE_BUS" not in os.environ:
        extra = [str(SRC / "pylib"), str(SRC / "daemon"), os.environ.get("PYTHONPATH", "")]
        os.environ.update(V4_SMOKE_BUS="1", PYTHONPATH=os.pathsep.join(filter(None, extra)))
        os.execvp("dbus-run-session", ["dbus-run-session", "--", sys.executable, __file__])
    sys.path[:0] = [str(SRC / "pylib"), str(SRC / "daemon")]
    sys.exit(main())
