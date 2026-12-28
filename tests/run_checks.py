#!/usr/bin/env python3
"""Runs the checks, on Linux and Windows, and says which were left out and why.

    python tests/run_checks.py                  every check that this system can run
    python tests/run_checks.py engine looks     only those with one of these in their name, or the one that has it as its whole name
    python tests/run_checks.py --list           what would run, and why the others would not
    python tests/run_checks.py --part 2/5       the second of five parts that take about as long as each other, for five computers at once

The checks run one after the other on a copy of the app in a temporary folder, with an instance name, a data folder and a home of their own:
they never meet a V4 Lighting that is running, and never read or change the user's presets. support/guard keeps them from real devices and the
makers' programs. tests/hardware/ is left out: those are for a person with the device.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = sys.platform == "win32"
USERS = "looks*.json", "history.json", "profiles*.json", "style.txt", "lights.json", "*.log*", "*.tmp", "*.ChromaEffects", "backups", "pictures"  # never copied
LIMIT = 1800  # seconds for one check
# Minutes that the long ones take on a build server with two cores, to share them out: see --part. All others count as one
MINUTES = {"window_check.py": 18, "window_flows_check.py": 14, "native/mouse_check.sh": 11, "adding_check.py": 9, "families_check.py": 9, "service_check.py": 8,
           "mouse_check.py": 7, "native/engine_check.py": 7, "razer_check.py": 6, "games_scene_check.py": 4, "scenes_check.py": 8, "music_check.py": 12, "music_scenes_check.py": 4, "start_check.py": 6, "network_lamps_check.py": 5, "native/room_light_check.py": 4,
           "hid_windows_check.py": 3, "razer_settings_check.py": 3, "tester_check.py": 3, "native/lamparray_check.sh": 2, "native/light_link_check.sh": 2, "native/bus_light_check.sh": 2, "native/driver_check.sh": 2, "network_govee_check.py": 2, "pointer_check.py": 3}


def each(reason, *names):
    return dict.fromkeys((f"{name}_check.py" for name in names), reason)


# Why a check does not run on Windows. What is not here runs there.
LINUX = {
    **each("its made-up device is a library that Linux loads in front of the system's (cc, LD_PRELOAD)", "asus_mouse", "bus", "corsair", "key_light", "lamparray",
           "mouse", "mouse_storage", "native/controls", "native/logitech", "qmk", "razer", "razer_settings", "start", "steelseries"),
    **each("drives the window on a virtual X display, with made-up devices on a private D-Bus (the resource module)", "adding", "tester", "window", "window_flows"),
    **each("runs in an empty network of its own (unshare, fcntl)", "network", "network_govee", "network_lamps", "network_lifx", "network_nanoleaf", "network_twinkly"),
    **each("a logind of its own on a private D-Bus (fcntl, python3-gi)", "service", "sleep"),
    **each("Bluetooth through BlueZ, stood in for by Unix sockets", "light_link", "strip_day", "strip_same"),
    **each("reads the Linux Razer backend, which needs Linux's error numbers", "catalog", "two_programs"),
    **each("strips on a serial port are Linux-only (fcntl)", "serial"),
    **each("the made-up /sys has names that Windows can't give a file", "cooling", "kernel"),
    "fields_check.py": "compiles a view into the engine with cc",
    "storm_check.py": "compiles a view into the engine with gcc, and damaged copies of it",
    "outputs_check.py": "needs OpenRazer's daemon, which is for Linux",
    "smoke_test.py": "needs OpenRazer's daemon, which is for Linux",
}
NEEDS = {**dict.fromkeys(("outputs_check.py", "smoke_test.py"), ("OPENRAZER_SRC",)), "razer_check.py": ("OPENRAZER_SRC", "OPENRGB_SRC"),
         "razer_settings_check.py": ("OPENRAZER_SRC",), "original_check.py": ("OPENRGB_SRC",)}  # variables that name a source checkout
PARTS = {"native/razer_check.sh": "razer_check.py"}  # needs what the other one writes for it
BY_HAND = {"space_check.py": "a trial of one computer's screen and graphics card: run it with python"}  # no runner has these


def checks():
    tests = ROOT / "tests"
    found = [*tests.glob("*_check.py"), *tests.glob("native/*_check.py"), *tests.glob("*_check.sh"), *tests.glob("native/*_check.sh"), tests / "smoke_test.py"]
    return sorted(path.relative_to(tests).as_posix() for path in found if path.is_file())


def left_out(name):
    """Why this system can't run the check, or "" if it can."""
    if name in PARTS:
        return f"{PARTS[name]} runs it"
    if name in BY_HAND:
        return BY_HAND[name]
    if WINDOWS and (name in LINUX or name.endswith(".sh")):
        return LINUX.get(name, "a shell script for Linux")
    if missing := [variable for variable in NEEDS.get(name, ()) if not os.environ.get(variable)]:
        return f"set {' and '.join(missing)} to a source checkout, see the top of the check"
    return ""


def share(names, part):
    """Those of `names` that belong to this part, "2/5". Each goes to the part that has least to do so far, the longest first."""
    number, parts = map(int, part.split("/"))
    if not 1 <= number <= parts:
        raise ValueError(part)
    loads = [[0, i, []] for i in range(parts)]
    for name in sorted(names, key=lambda name: (-MINUTES.get(name, 1), name)):
        least = min(loads)
        least[0] += MINUTES.get(name, 1)
        least[2].append(name)
    return sorted(loads[number - 1][2])


def copy(to):
    """The app as a fresh clone has it."""
    def left(folder, names):
        root = Path(folder) == ROOT
        patterns = shutil.ignore_patterns("__pycache__", ".git", ".claude", ".serena", *(USERS if root else ()))
        return patterns(folder, names)
    shutil.copytree(ROOT, to, ignore=left)
    return to


def environment(work, name):
    """For one check: nothing in it leads to the user's app or files."""
    own = work / name.replace("/", "-")
    for folder in ("data", "home", "config", "run", "temp", "programdata"):
        (own / folder).mkdir(mode=0o700, parents=True)
    env = dict(os.environ)
    for variable in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
        env.pop(variable, None)
    env.update(XDG_CONFIG_HOME=str(own / "config"), XDG_CACHE_HOME=str(work / "cache"), XDG_RUNTIME_DIR=str(own / "run"), PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
               PYTHONPATH=os.pathsep.join(filter(None, (str(work / "app/tests/support/guard"), env.get("PYTHONPATH")))))
    for variable in ("V4_INSTANCE", "V4_DATA"):  # of whoever started this
        env.pop(variable, None)
    if WINDOWS:  # secrets.folder(), SteelSeries GG's address and temporary files all come from these
        env.update(V4_INSTANCE=f"check-{os.getpid()}-{own.name}", V4_DATA=str(own / "data"), LOCALAPPDATA=str(own / "home"),
                   APPDATA=str(own / "home"), USERPROFILE=str(own / "home"), PROGRAMDATA=str(own / "programdata"),
                   TEMP=str(own / "temp"), TMP=str(own / "temp"), QT_QPA_PLATFORM="offscreen")  # no window of a check is shown
    else:  # XDG_RUNTIME_DIR keeps the locks apart, and a check's own copy of the app has its data beside the program
        env.update(V4_PCI=str(own / "no-cards"), V4_MODULES=str(own / "no-memory"))  # what is really in this computer is no matter of a check
        env.update(HOME=str(own / "home"), V4_OUTER_NET=os.readlink("/proc/self/ns/net"))  # support/guard keeps every process in it off the network
    return env


def run(app, work, name):
    """(whether it passed, what it said)"""
    path = app / "tests" / name
    command = ["bash", str(path)] if name.endswith(".sh") else [sys.executable, str(path)]
    with open(work / "output", "w+b") as output:  # not a pipe: a process that a check leaves behind would hold it open
        process = subprocess.Popen(command, cwd=app, env=environment(work, name), stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                                   start_new_session=not WINDOWS)
        try:
            code = process.wait(LIMIT)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            if process.poll() is None:  # with all that it started
                if WINDOWS:
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
                else:
                    os.killpg(process.pid, 9)
                process.wait()
        output.seek(0)
        said = output.read().decode(errors="replace")
    return code == 0, said + ("" if code is not None else f"\nStopped after {LIMIT} s")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="run only the checks with one of these in their name")
    parser.add_argument("--part", metavar="N/M", help="run only this one of M parts")
    parser.add_argument("--list", action="store_true", help="only say what would run")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")  # what a check said may hold what this terminal can't show
    every = checks()
    wanted = [name for name in every if not args.names or any(word == name if word in every else word in name for word in args.names)]
    if args.part:
        idle = [name for name in wanted if left_out(name)]
        try:
            wanted = share([name for name in wanted if name not in idle], args.part) + idle * args.part.startswith("1/")
        except ValueError:
            parser.error("--part wants something like 2/5")
    if not wanted:
        sys.exit("No check has such a name")
    if args.list:
        for name in wanted:
            reason = left_out(name)
            print(f"{'SKIP' if reason else 'RUN '}  {name}{': ' + reason if reason else ''}")
        return
    bad, skipped = [], 0
    work = Path(tempfile.mkdtemp(prefix="v4-checks-"))
    try:
        app = copy(work / "app")
        for name in wanted:
            if reason := left_out(name):
                skipped += 1
                print(f"SKIP  {name}: {reason}", flush=True)
                continue
            begin = time.monotonic()
            passed, said = run(app, work, name)
            print(f"{'PASS' if passed else 'FAIL'}  {name} ({time.monotonic() - begin:.0f} s)", flush=True)
            lines = said.splitlines()
            bad += [] if passed else [name]
            if passed:
                lines = [line for line in lines if line.startswith("SKIP")]  # what it left out
            for line in lines:
                print("      " + line, flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"{len(wanted) - len(bad) - skipped} passed, {len(bad)} failed, {skipped} left out" + (f". Failed: {', '.join(bad)}" if bad else ""))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
