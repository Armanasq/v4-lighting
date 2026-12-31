#!/usr/bin/env python3
"""Checks what differs between the systems, on either of them: stand-ins take the place of Windows, GNOME and the sound system. No key press is
read and nothing is played or recorded; on Windows it also asks the real system what it can ask without changing anything.

    python tests/platform_check.py

  layout    on Windows the key at a place is found by the layout in front: on a French one "A" lights where a US keyboard has Q
  sound     on Windows playback is opened anew when the default output device changes
  idle      on Wayland GNOME says how long nobody used the computer. Where nothing can say it, idle_reader() returns None
  others    on Windows other lighting programs are found, and those that the app lights through are not among them
  setup     on Windows nothing of the setup for Linux runs
  python    on Linux a virtual environment with all that the app needs is kept, and one without NumPy is left for the system's Python.
            The window can say why a service did not start
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from v4.core import ipc, keys  # noqa: E402
from v4.core.layout import NAMES, TYPING, WINDOWS_KEYS  # noqa: E402
from v4.devices import untried  # noqa: E402
from v4.engine import inputs  # noqa: E402
from v4.system import setup  # noqa: E402

WINDOWS = sys.platform == "win32"
bad = []


def check(name, ok, detail=""):
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<7} {detail}")


def layout():
    us = {scan: next(vk for vk, one in WINDOWS_KEYS.items() if one == place) for scan, place in TYPING.items()}
    french = {**us, 0x10: ord("A"), 0x1E: ord("Q"), 0x11: ord("Z"), 0x2C: ord("W")}  # AZERTY
    now, down = [0], set()
    user = types.SimpleNamespace(GetForegroundWindow=lambda: 1, GetWindowThreadProcessId=lambda window, _: 7,
                                 GetKeyboardLayout=lambda thread: now[0], MapVirtualKeyExW=lambda scan, kind, layout: (us, french)[layout][scan],
                                 GetAsyncKeyState=lambda vk: -32768 if vk in down else 0)
    read, seen = keys._windows_reader(user), []
    for now[0], vk in ((0, "A"), (1, "A"), (1, "Q"), (1, "W"), (0, "W")):
        down = {ord(vk)}
        seen.append(read())
    wanted = [{NAMES[name]} for name in ("A", "Q", "A", "Z", "W")]
    now[0], down = 1, {160, 37}  # left Shift and the arrow, the same everywhere
    check("layout", seen == wanted and read() == {NAMES["LShift"], NAMES["←"]} and len(TYPING) == 48, f"{seen}")
    if WINDOWS:
        user = keys._user32()
        layout = user.GetKeyboardLayout(0)
        found = [user.MapVirtualKeyExW(scan, 1, layout) for scan in TYPING if scan != 86]  # the ISO key is not in every layout
        check("layout", all(found) and len(set(found)) == len(found), f"this computer's layout names {len(set(found))} of {len(found)} places")


def sound():
    playing, opened, closed, within, together, ended = ["speakers"], [], [], [], [], []

    def slowly(act=lambda: None):
        """One call into PortAudio. It ends the program if two threads are in there at once: so it did on Windows when one music profile followed another."""
        within.append(1)
        time.sleep(.02)
        together.append(len(within))
        within.pop()
        return act()

    class Audio:
        __init__ = lambda self: slowly()
        __enter__ = lambda self: self
        __exit__ = lambda self, *_: self.terminate()
        terminate = lambda self: slowly(lambda: ended.append(1))
        get_default_wasapi_loopback = lambda self: {"defaultSampleRate": 48000, "maxInputChannels": 2, "index": 1}

        def open(self, **_):
            slowly(lambda: opened.append(playing[0]))
            return types.SimpleNamespace(is_active=lambda: True, close=lambda: slowly(lambda: closed.append(opened[-1])))

    kept = inputs._default_output, sys.modules.get("pyaudiowpatch")
    inputs._default_output = lambda: playing[0]
    sys.modules["pyaudiowpatch"] = types.SimpleNamespace(PyAudio=Audio, paFloat32=1, paContinue=0)
    try:
        one = inputs.Sound.__new__(inputs.Sound)
        one.stop, one.fresh, one.chunks, one.gain, one.release = threading.Event(), threading.Event(), [], 0, .14
        for turn, change in enumerate(("headphones", None)):
            thread = threading.Thread(target=one._windows, daemon=True)
            thread.start()
            thread.join(1.5)
            still = thread.is_alive()  # nothing changed yet
            playing[0] = change or playing[0]
            if not change:
                one.stop.set()
            thread.join(3)
            if not still or thread.is_alive():
                break
        check("sound", (turn, opened, closed) == (1, ["speakers", "headphones"], ["speakers", "headphones"]), f"opened on {opened}")
        together.clear(), ended.clear()
        stops, threads = [], []
        for _ in range(8):      # as many music profiles, one after the other: each closes while the next one opens
            one = inputs.Sound.__new__(inputs.Sound)
            one.stop, one.fresh, one.chunks, one.gain, one.release = threading.Event(), threading.Event(), [], 0, .14
            for stop in stops:
                stop.set()
            stops.append(one.stop), threads.append(threading.Thread(target=one._windows, daemon=True))
            threads[-1].start()
            time.sleep(.05)
        stops[-1].set()
        for thread in threads:
            thread.join(5)
        check("one by one", max(together) == 1 and len(ended) == 8, f"at most {max(together)} threads in PortAudio at once, ended {len(ended)} of 8 times")
    finally:
        inputs._default_output = kept[0]
        sys.modules.pop("pyaudiowpatch") if kept[1] is None else sys.modules.update(pyaudiowpatch=kept[1])
    if WINDOWS:
        first, second = inputs._default_output(), inputs._default_output()
        check("sound", first == second and (first is None or first.startswith("{")), "Windows names its default output" if first else "no output device here")


def idle():
    kept = inputs.WINDOWS, inputs.subprocess.run, os.environ.get("XDG_SESSION_TYPE")
    answer = [(0, "(uint64 301500,)\n")]
    inputs.WINDOWS, os.environ["XDG_SESSION_TYPE"] = False, "wayland"
    inputs.subprocess.run = lambda command, **_: types.SimpleNamespace(returncode=answer[0][0], stdout=answer[0][1])
    try:
        read = inputs.idle_reader()
        first = read and read()
        answer[0] = 1, ""  # GNOME Shell starts again
        time.sleep(1.3)
        later = read()
        check("idle", (first, later) == (301.5, 0), f"GNOME on Wayland: {first} s, then {later} s when it says nothing")
        check("idle", inputs.idle_reader() is None and inputs.NO_IDLE, "another desktop on Wayland: it can't say")
    finally:
        inputs.WINDOWS, inputs.subprocess.run = kept[:2]
        os.environ.pop("XDG_SESSION_TYPE") if kept[2] is None else os.environ.update(XDG_SESSION_TYPE=kept[2])


def others():
    listed = json.loads((ROOT / "v4/devices/products/programs.json").read_text(encoding="utf-8"))["win32"]
    kept = untried.WINDOWS, untried.THROUGH, untried.programs, untried._programs
    untried.WINDOWS, untried.programs = True, lambda: listed
    untried.THROUGH = {"Razer Synapse": ("1532:",), "SteelSeries GG": ("1038:113a", "1038:1146")}
    untried._listed.cache_clear()
    try:
        def warns(*running):
            untried._programs, untried._seen = lambda: list(running), (0., ())
            return [untried.beside(id).partition(" is running")[0] for id in ("1532:0287", "1038:113a")]
        makers = warns("razer synapse 3.exe", "steelseriesgg.exe", "explorer.exe")
        other = warns("razer synapse 3.exe", "signalrgb.exe")
        check("others", makers == ["", ""] and other == ["SignalRGB", "SignalRGB"], f"the makers' own {makers}, another {other}")
    finally:
        untried.WINDOWS, untried.THROUGH, untried.programs, untried._programs = kept
        untried._listed.cache_clear()
        untried._seen = 0., ()
    if WINDOWS:
        names = untried._programs()
        check("others", Path(sys.executable).name.lower() in names and "system" in names, f"Windows names {len(names)} programs, this one among them")


def windows_setup():
    ran = []
    kept = setup.WINDOWS, setup.subprocess.run, setup.former.remove
    setup.WINDOWS, setup.former.remove = True, lambda: ran.append("former")
    setup.subprocess.run = lambda *arguments, **_: ran.append(arguments)
    try:
        said = [setup.run(["compiler"]), setup.about("compiler"), setup.about("sound"), setup.outdated(), setup.missing(), setup.done("compiler")]
        check("setup", not ran and said[0] == (False, setup.REPAIR) and said[1] == said[2] == ("What to do", setup.REPAIR) and said[3:] == [[], [], False],
              f"ran {ran or 'nothing'}")
    finally:
        setup.WINDOWS, setup.subprocess.run, setup.former.remove = kept


def python():
    if WINDOWS:
        return
    found = {}
    with tempfile.TemporaryDirectory() as folder:
        venv.create(folder, with_pip=False)
        packages = next(Path(folder).glob("lib/python*/site-packages"))
        for name in ("PySide6", "dbus", "gi", "numpy"):
            code = "import os, runpy, sys; os.execv = lambda program, _: sys.exit(program); runpy.run_path(sys.argv[1], run_name='x'); print('kept')"
            found[name] = subprocess.run([f"{folder}/bin/python", "-c", code, ROOT / "v4lighting.py"], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": ""})
            (packages / f"{name}.py").touch()
        found["all"] = subprocess.run([f"{folder}/bin/python", "-c", code, ROOT / "v4lighting.py"], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": ""})
        (Path(folder) / "service-errors.log").write_text("Python is missing numpy. Open V4 Lighting to install it.\n")
        kept, ipc.data = ipc.data, lambda: Path(folder)
        why, ipc.data = ipc.last_error(), kept
    said = {name: (run.stdout + run.stderr).strip() for name, run in found.items()}
    check("python", said == {**dict.fromkeys(said, "/usr/bin/python3"), "all": "kept"}, f"{said}")
    check("python", why.startswith("Python is missing numpy"), why)


layout(), sound(), idle(), others(), windows_setup(), python()
print(f"FAILED: {', '.join(bad)}" if bad else "Platform check: PASS")
sys.exit(bool(bad))
