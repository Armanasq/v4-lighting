#!/usr/bin/env python3
"""Runs the checks, on Linux and Windows, and says which were left out and why.

    python tests/run_checks.py                  every check that this system can run
    python tests/run_checks.py engine looks     only those with one of these in their name
    python tests/run_checks.py --list           what would run, and why the others would not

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
USERS = "looks*.json", "history.json", "profiles*.json", "style.txt", "lights.json", "*.log*", "*.tmp", "*.ChromaEffects"  # never copied
LIMIT = 1800  # seconds for one check


def each(reason, *names):
    return dict.fromkeys((f"{name}_check.py" for name in names), reason)


# Why a check does not run on Windows. What is not here runs there.
LINUX = {
    **each("its made-up device is a library that Linux loads in front of the system's (cc, LD_PRELOAD)", "asus_mouse", "corsair", "families", "lamparray",
           "mouse", "mouse_storage", "native/controls", "native/logitech", "qmk", "razer", "start", "steelseries"),
    **each("drives the window on a virtual X display, with made-up devices on a private D-Bus (the resource module)", "adding", "tester", "window", "window_flows"),
    **each("runs in an empty network of its own (unshare, fcntl)", "network", "network_govee", "network_lamps", "network_lifx", "network_nanoleaf", "network_twinkly"),
    **each("a logind of its own on a private D-Bus (fcntl, python3-gi)", "service", "sleep"),
    **each("Bluetooth through BlueZ, stood in for by Unix sockets", "light_link", "strip_day", "strip_same"),
    **each("reads the Linux Razer backend, which needs Linux's error numbers", "catalog", "two_programs"),
    **each("strips on a serial port are Linux-only (fcntl)", "serial"),
    **each("the made-up /sys has names that Windows can't give a file", "kernel"),
    "outputs_check.py": "needs OpenRazer's daemon, which is for Linux",
    "smoke_test.py": "needs OpenRazer's daemon, which is for Linux",
}
NEEDS = dict.fromkeys(("outputs_check.py", "smoke_test.py"), "OPENRAZER_SRC")  # variables that name a source checkout
BY_HAND = {"space_check.py": "a trial of one computer's screen and graphics card: run it with python"}  # no runner has these


def checks():
    tests = ROOT / "tests"
    found = [*tests.glob("*_check.py"), *tests.glob("native/*_check.py"), *tests.glob("*_check.sh"), *tests.glob("native/*_check.sh"), tests / "smoke_test.py"]
    return sorted(path.relative_to(tests).as_posix() for path in found if path.is_file())


def left_out(name):
    """Why this system can't run the check, or "" if it can."""
    if name in BY_HAND:
        return BY_HAND[name]
    if WINDOWS and (name in LINUX or name.endswith(".sh")):
        return LINUX.get(name, "a shell script for Linux")
    if name in NEEDS and not os.environ.get(NEEDS[name]):
        return f"set {NEEDS[name]} to a source checkout, see the top of the check"
    return ""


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
    env.update(V4_INSTANCE=f"check-{os.getpid()}-{own.name}", V4_DATA=str(own / "data"), XDG_CONFIG_HOME=str(own / "config"),
               XDG_CACHE_HOME=str(work / "cache"), XDG_RUNTIME_DIR=str(own / "run"), PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
               PYTHONPATH=os.pathsep.join(filter(None, (str(work / "app/tests/support/guard"), env.get("PYTHONPATH")))))
    if WINDOWS:  # secrets.folder(), SteelSeries GG's address and temporary files all come from these
        env.update(LOCALAPPDATA=str(own / "home"), APPDATA=str(own / "home"), USERPROFILE=str(own / "home"), PROGRAMDATA=str(own / "programdata"),
                   TEMP=str(own / "temp"), TMP=str(own / "temp"), QT_QPA_PLATFORM="offscreen")  # no window of a check is shown
    else:
        env.update(HOME=str(own / "home"))
    return env


def run(app, work, name):
    """(whether it passed, what it said)"""
    path = app / "tests" / name
    command = ["sh", str(path)] if name.endswith(".sh") else [sys.executable, str(path)]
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
    parser.add_argument("--list", action="store_true", help="only say what would run")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")  # what a check said may hold what this terminal can't show
    wanted = [name for name in checks() if not args.names or any(word in name for word in args.names)]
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
            for line in [line for line in lines if line.startswith("SKIP")] if passed else lines[-40:]:  # of a check that passed: what it left out
                print("      " + line, flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"{len(wanted) - len(bad) - skipped} passed, {len(bad)} failed, {skipped} left out" + (f". Failed: {', '.join(bad)}" if bad else ""))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
