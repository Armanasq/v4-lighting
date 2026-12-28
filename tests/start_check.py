#!/usr/bin/env python3
"""Check of the way from a fresh download to working lights, and of keeping it. Nothing is installed or loaded from the internet. About 2 minutes.

    python3 tests/start_check.py [part ...]

It runs in namespaces of its own: no network, no devices, no session, no rules of this computer, a home folder of its own. It needs gcc. Without PySide6 (V4_QT names
its folder) the part "qt" is skipped. V4_APP names another copy of the app to check instead of this one.

Pass criteria, written before the first run:
  headers   for every file in v4/native: a change of any file that gcc -MM names for it changes the name of what is compiled. That holds for
            the engine, the room and the mouse helper too, whose files are listed by hand
  damaged   a compiled driver and engine that a power failure emptied is compiled again, and then loads
  useless   a compiler that makes useless files is started once for a driver, not each time that it is asked for
  compiler  is missing if there is none, whatever was compiled before
  packages  Debian's PySide6 is used from 6.9 on, with all parts that the window imports. With none or 6.8.2 the system gets only libraries.
            Arch's comes with QtSvg. A cc without the headers of C is not enough for the mouse helper
  qt        PySide6 without QtQuick, without one of the parts of QtQuick, or 6.8 counts as missing. The app's own copy goes before it
  question  a part that is there but can't be used is asked for once. Then the app ends with code 1 and says so
  folder    from a folder that can't be written, as a package installs, --select works and saves in the user's folder, and the service runs
  quit      --quit also ends a service that is still building the engine
  updated   the app's files change while the service runs, or it is a version that does not say which one it is: --select and the window each end it in the
            normal way, lights given back, and one of the new version runs. The same version goes on. Another copy takes the lights only if its
            RELEASE is higher, and the older one, also with its window open, does not take them back in 12 s
  menu      GLib reads the exact path back from the menu entry, with spaces, umlauts, %, $, quotes, ` and \\ in it. It is installed without GNOME too
  saved     3 processes that add 40 lights each at the same moment: 120 are there
  key       a new key of a bridge ends the running connection
  length    a light whose length the user changes every 2 s for 16 s is never away for more than 4 s
  swapped   setup's files are exchanged after the button was pressed, while the password window is open, and while packages are installed: root runs
            and installs what was there before. What is changed on its way to root is refused and nothing is done. The password window can
            show the app's name and the jobs
  rules     the rules as written, read by a small udev here: each interface in the lists is opened with a description of its own, and none with
            keys, in six ways to write them, by either rule. An ITE ce00 is opened as release 0.03 and not as 0.02
  renewed   a rule for each of the two jobs, written by an older version, and the one that earlier versions had for OpenRGB: all lights go on, the window's line says that there is a newer one, with a
            button. --setup names it too. The button writes this version's rules, for the same QMK keyboard, takes away the one for OpenRGB, and closes what only the old rule had opened.
            Then the line is gone. With no rule or this version's there is none, and none is asked again after a change of the app that leaves the rules alone
  faster    a Bluetooth light that waits for a faster connection, in the service, with setup's script as root of a made-up system:
              nothing installed: the line says what could be better, "ready" stays, its button installs the program for root, with its polkit rule for the person
              at the computer only, and the light gets it at once, without a restart. The line is gone. --setup never names it as missing
              with an older access rule too: one button for both, one password, both are done, and before it the text says both
              the program of another version: "renew" brings the new one
              access is missing, the lights are released, or not ready: that is said and nothing about being faster
              its removal leaves nothing, and the program for the mouse stays
  bus       the program for lights on graphics cards and memory: built, for root, with a polkit rule for the person at the computer, i2c-dev loaded (a stand-in
            that writes down what it was asked) and named for the next start. It refuses nonsense with 2. Taking it away leaves only the count. It is
            never counted as missing, and its text has the limits and that nobody here tried it
  removed   after --uninstall a connected device that only our rule opened is closed again, one that another rule opens too stays open, and one that we
            never opened stays as it is
  uninstall a cancelled password: neither "Nothing was changed" nor "Removed." is said, as the rest is deleted
  relative  the rule is complete and the mouse helper is built also if the script is started from its own folder
  gone      earlier versions could get, start and use OpenRGB. No file of the app has its port, the place that it came from, an option of its server, its
            settings file, or one of the modules, jobs and lists that did that, and no file is named after it
  former    the service with what such a version left: "lights": {"openrgb": {"on": true, "memory": true}}, its copy of OpenRGB, one in the PATH, and a
            server that listens at OpenRGB's port. No traceback, neither is started, nobody connects, the status does not name it, and a change of
            that setting keeps the lights as they are. The server that the old note proves to be ours is ended, and the note is gone. One that the note
            does not prove, as its beginning is another or is missing, or that has no note, goes on. Started again, the service ends nothing more
            The next setup, also with nothing to do, and --uninstall delete the copy, both folders of settings and what is left of a download. The user's
            own OpenRGB, its settings and other files stay. The rule goes with the next job that needs the password, and with --uninstall, but only if
            its first line says that it is ours
  ended     setup that is ended while it builds the helper leaves no file behind
  found     hand-made devices: a doubled maker's name, one without a name, a Bluetooth mouse whose address is no serial number, a laptop's touchpad (left
            out), two equal mice (both kept), a serial number of zeros (not shown); its release, power, interfaces and mouse buttons as its files say. The
            same from an answer of Windows, where a camera is left out
  jobs      root's script with a stand-in for apt: the package list is fetched once and only if needed, two jobs need one password, a failure names the
            package, an unknown job does nothing
  offered   the real window and service with two simulated devices, by a user without access to one: "Allow access" is offered, a cancelled password is
            told, and after the right one both are lit and the offer is gone. The number of the model stands only under what comes from lists. A mouse
            that is plugged in is new after a search, said to have no driver, and gone after the next one
  garbage   an older service that holds the lock and writes nonsense into the shared memory: the window stays, and within 15 s both devices are lit
  told      before the mouse helper: that all programs can start it, that the mouse may wear out, how often it writes, and that a compiler may come along
  traces    this check leaves nothing in the app's folder, where the next one would take it for the user's settings
  words     a full disk and a silent Bluetooth lamp are named as what they are
"""
import functools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
APP = Path(os.environ.get("V4_APP") or HERE).resolve()
if os.environ.get("V4_INSIDE") != "1":
    folder = Path(tempfile.mkdtemp(prefix="v4-start-"))
    for name in ("run", "home"):
        (folder / name).mkdir(mode=0o700)
    qt = os.environ.get("V4_QT") or next(iter(sorted((Path.home() / ".local/share/v4-lighting").glob("qt-*/"))), "")
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C.UTF-8", "HOME": str(folder / "home"), "XDG_RUNTIME_DIR": str(folder / "run"),
           "V4_HIDRAW": str(folder / "none"), "PYTHONPATH": os.environ.get("PYTHONPATH", ""), "PYTHONDONTWRITEBYTECODE": "1", "V4_INSIDE": "1",
           "V4_APP": str(APP), "V4_QT": str(qt), "V4_TMP": str(folder), "QT_QPA_PLATFORM": "offscreen"}
    try:
        sys.exit(subprocess.run(["unshare", "-rmn", "--pid", "--fork", "--kill-child", "--mount-proc", "sh", "-c",
                                 'mount -t tmpfs none /run; mount -t tmpfs none /sys; [ ! -d /etc/udev/rules.d ] || mount -t tmpfs none /etc/udev/rules.d; ip link set lo up; exec "$@"', "sh", sys.executable, __file__, *sys.argv[1:]],
                                env=env).returncode)
    finally:
        shutil.rmtree(folder, ignore_errors=True)

signal.signal(signal.SIGTERM, signal.SIG_DFL)  # some versions of unshare leave it ignored
TMP, QT = Path(os.environ["V4_TMP"]), os.environ["V4_QT"]
bad, run_count = [], 0


def check(name, ok, detail=""):
    global run_count
    run_count += 1
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def home():
    """Variables for a user who has never started the app."""
    folder = Path(tempfile.mkdtemp(dir=TMP))
    (folder / "run").mkdir(mode=0o700)
    return {**os.environ, "HOME": str(folder), "XDG_RUNTIME_DIR": str(folder / "run")}


def py(code, *arguments, env=None, **more):
    """Run code that uses the app, in a process of its own."""
    result = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(APP)!r})\n{code}", *map(str, arguments)], env=env or home(),
                            capture_output=True, text=True, timeout=300, **more)
    return result.stdout.strip() or "(nothing) " + (result.stderr.strip().splitlines() or [""])[-1]


def stub(name, text, folder=None):
    folder = folder or Path(tempfile.mkdtemp(dir=TMP))
    (folder / name).write_text("#!/bin/sh\n" + text)
    (folder / name).chmod(0o755)
    return folder


def copy(name="app"):
    """A copy of the app that the user has unpacked somewhere."""
    folder = Path(tempfile.mkdtemp(dir=TMP)) / name
    shutil.copytree(APP / "v4", folder / "v4", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(APP / "v4lighting.py", folder)
    return folder


def headers():
    needs = {}
    native = APP / "v4/native"
    for source in sorted(native.glob("*.c")):
        rule = subprocess.run(["gcc", "-MM", str(source)], capture_output=True, text=True).stdout.replace("\\\n", " ")
        needs[source.name] = {Path(word).name for word in re.findall(r"native/[\w.]+", rule)}
    found = json.loads(py("""import json; from v4.engine import music, native, room_light; from v4.system import setup
print(json.dumps({"engine.c": [p.name for p in native.SOURCES], "music.c": [p.name for p in music.SOURCES], "room_light.c": [p.name for p in room_light.SOURCES]}))"""))
    found["mouse_light.c"] = [*json.loads(py("import json; from v4.system import setup; print(json.dumps([Path(name).name for name in setup.MOUSE_SOURCES]))".replace("import json;", "import json; from pathlib import Path;")))]
    found["light_link.c"] = [Path(name).name for name in json.loads(py("import json; from v4.system import setup; print(json.dumps(setup.LINK_SOURCES))"))]
    found["key_light.c"] = [Path(name).name for name in json.loads(py("import json; from v4.system import setup; print(json.dumps(setup.KEY_SOURCES))"))]
    for driver in re.findall(r"\w+\.c", " ".join(found["key_light.c"][:-1])):  # they become one program with it
        rule = subprocess.run(["gcc", "-MM", "-DHL_KEYS", str(native / driver)], capture_output=True, text=True).stdout.replace("\\\n", " ")
        needs["key_light.c"] |= {Path(word).name for word in re.findall(r"native/[\w.]+", rule)}
        del needs[driver]
    found["bus_light.c"] = [Path(name).name for name in json.loads(py("import json; from v4.system import setup; print(json.dumps(setup.BUS_SOURCES))"))]
    folder = copy()
    wanted = {name: sorted(files) for name, files in needs.items() if name not in found}
    missed = json.loads(py("""import json; from pathlib import Path; from v4.system import setup
setup.PACKAGE, wanted, missed = Path(sys.argv[1]), json.loads(sys.argv[2]), []
name = lambda: setup._driver_path.__wrapped__(Path(source).stem)
for source, files in wanted.items():
    for file in files:
        path = setup.PACKAGE / "native" / file
        text, before = path.read_bytes(), name()
        path.write_bytes(text + b"/* a corrected list */\\n")
        if name() == before: missed.append(f"{source}: {file}")
        path.write_bytes(text)
print(json.dumps(missed))""", folder / "v4", json.dumps(wanted)))
    missed += [f"{name}: {file}" for name in found for file in needs[name] ^ set(found[name])]
    check("headers", needs and all(needs.values()) and not missed, f"{len(needs)} files with {sum(map(len, needs.values()))} sources, not noticed: {missed or 'none'}")


def damaged():
    for what, code in (("driver", "from v4.system.setup import build_driver; path = build_driver('ite8291')"),
                       ("engine", "from v4.engine import native; path = native.build()")):
        env = home()
        path = Path(py(code + "; print(path)", env=env))
        path.write_bytes(b"")
        check("damaged", py(code + "; import ctypes; ctypes.CDLL(str(path)); print('loads')", env=env) == "loads", what)


def useless():
    count = TMP / "count"
    count.write_text("")
    folder = stub("cc", f'echo x >>"{count}"; while [ $# -gt 0 ]; do [ "$1" != -o ] || echo junk >"$2"; shift; done')
    env = home()
    py("from v4.system.setup import build_driver\nfor _ in range(5): build_driver('ite8291')", env={**env, "PATH": f"{folder}:{env['PATH']}"})
    check("useless", count.read_text() == "x\n", f"compiled {len(count.read_text().split())} times for 5 calls")


def compiler():
    env = home()
    before = py("from v4.system import setup; print(setup.done('compiler'))", env=env)
    without = Path(tempfile.mkdtemp(dir=TMP))
    after = py("from v4.system import setup; print(setup.done('compiler'))", env={**env, "PATH": str(without)})
    check("compiler", (before, after) == ("True", "False"), f"with one {before}, removed {after}")


def packages():
    script = (APP / "v4/system/setup-root.sh").read_text()
    assert script.rstrip().endswith('main "$@"')
    part = TMP / "functions.sh"
    part.write_text(script.rstrip().removesuffix('main "$@"'))

    def names(manager, job, folder):
        return subprocess.run(["sh", "-c", f'. "{part}"; PATH="{folder}:$PATH"; manager={manager}; packages {job}'],  # it sets a PATH of its own
                              capture_output=True, text=True, cwd="/").stdout.split()
    needed = {f"qml6-module-{word.lower().replace('.', '-').replace('-basic', '')}" for file in (APP / "v4/window/qml").rglob("*.qml")
              for word in re.findall(r"^import (QtQuick[\w.]*)", file.read_text(), re.M)}
    needed |= {f"python3-pyside6.{part.lower()}" for file in (APP / "v4/window").glob("*.py") for line in re.findall(r"PySide6[. ](?:import )?(.+)", file.read_text(), re.M)
               for part in re.findall(r"Qt\w+", line)}
    for version in ("", "6.8.2.1-4", "6.9.2-1", "6.10.0-1"):
        # Like the real one: nothing and an error for what does not exist
        folder = stub("apt-cache", f'[ -n "{version}" ] || exit 100; echo "Package: x"; echo "Version: {version}"')
        got = set(names("apt-get", "qt", folder))
        if version.startswith(("6.9", "6.10")):
            check("packages", needed and needed <= got, f"apt with {version}: lacking {sorted(needed - got) or 'nothing'} of {len(needed)}")
        else:
            check("packages", "libegl1" in got and not any("pyside" in name for name in got), f"apt with {version or 'none'}: {'only libraries' if 'libegl1' in got else sorted(got)}")
    got = names("pacman", "qt", TMP)
    check("packages", {"pyside6", "qt6-svg"} <= set(got), f"pacman: {got}")
    got = names("apt-get", "mouse", stub("cc", "exit 1"))
    check("packages", "libc6-dev" in got, f"mouse helper, cc without headers: {got}")


def trees():
    """PySide6 as packages leave it, of links to the real one."""
    def tree(*without):
        folder = Path(tempfile.mkdtemp(dir=TMP))

        def link(source, target):
            inside = [name for name in without if name.startswith(str(source.relative_to(QT)) + "/")]
            if any(source.match(name) for name in without):
                return
            if inside or source == Path(QT):
                target.mkdir(exist_ok=True)
                for child in source.iterdir():
                    link(child, target / child.name)
            else:
                target.symlink_to(source)
        link(Path(QT), folder)
        return folder
    old = Path(tempfile.mkdtemp(dir=TMP))
    (old / "PySide6").mkdir()
    (old / "PySide6/QtCore.py").write_text(f"""__version__, __version_info__ = "6.8.2", (6, 8, 2, "", "")
class QLibraryInfo:
    class LibraryPath: QmlImportsPath, PluginsPath = "qml", "plugins"
    path = staticmethod(lambda which: {str(Path(QT, "PySide6/Qt"))!r} + "/" + which)
""")
    for name in ("__init__", "QtWidgets", "QtQuick", "QtSvg", "QtGui", "QtQml"):
        (old / f"PySide6/{name}.py").write_text("")
    return {"whole": tree(), "without QtQuick": tree("PySide6/QtQuick.abi3.so"), "without Effects": tree("PySide6/Qt/qml/QtQuick/Effects"), "6.8.2": old}


def qt():
    if not QT:
        return print("SKIP  qt, question: no PySide6 here")
    made = trees()
    path = os.environ["PYTHONPATH"]
    for name, folder in made.items():
        said = py("from v4.system import qt; print(qt.problem() or 'fine')", env={**home(), "PYTHONPATH": f"{folder}:{path}"})
        check("qt", (said == "fine") == (name == "whole"), f"{name}: {said}")
    env = home()
    (Path(env["HOME"]) / ".local/share/v4-lighting").mkdir(parents=True)
    version = py("from v4.system import qt; print(qt.VERSION)")
    (Path(env["HOME"]) / f".local/share/v4-lighting/qt-{version}").symlink_to(made["whole"])
    said = py("from v4.system import qt; qt.load(); from PySide6 import QtCore; print(QtCore.__version__)", env={**env, "PYTHONPATH": f"{made['6.8.2']}:{path}"})
    check("qt", said not in ("", "6.8.2") and said[0].isdigit(), f"own copy next to 6.8.2: {said} is used")

    import pty
    app = copy()
    (app / "v4/window/app.py").write_text("raise ModuleNotFoundError(\"No module named 'PySide6.QtNew'\", name='PySide6.QtNew')\n")
    env, asked, seen = {**home(), "PYTHONPATH": f"{made['whole']}:{path}"}, 0, b""
    process, terminal = pty.fork()
    if not process:
        os.execve(sys.executable, [sys.executable, str(app / "v4lighting.py")], env)
    while asked < 4:
        try:
            seen += os.read(terminal, 4096)
        except OSError:
            break
        if b"[Y/n]" in seen:
            asked, seen = asked + 1, b""
            os.write(terminal, b"y\n")
    if asked == 4:
        os.kill(process, 9)
    code = os.waitstatus_to_exitcode(os.waitpid(process, 0)[1])
    check("question", (asked, code) == (1, 1) and b"can't use it" in seen, f"asked {asked} times, ended with {code}: {seen.decode().strip().splitlines()[-1:]}")


def ends(process, seconds):
    try:
        process.wait(seconds)
        return True
    except subprocess.TimeoutExpired:
        return False


def folder():
    app, env = copy(), home()
    subprocess.run(["mount", "--bind", app, app], check=True)
    subprocess.run(["mount", "-o", "remount,bind,ro", app], check=True)
    result = subprocess.run([sys.executable, app / "v4lighting.py", "--select", "next"], env=env, capture_output=True, text=True, timeout=120)
    saved = Path(env["HOME"]) / ".config/v4-lighting/looks.json"
    check("folder", result.returncode == 0 and "Traceback" not in result.stderr and saved.exists(),
          f"--select: code {result.returncode}, saved in the user's folder: {saved.exists()}, {result.stderr.strip()[-200:]}")
    end, log = time.monotonic() + 30, saved.with_name("status.log")
    while not (log.exists() and "Service started" in log.read_text()) and time.monotonic() < end:  # it takes no notice of a --quit from before
        time.sleep(.05)
    subprocess.run([sys.executable, app / "v4lighting.py", "--quit"], env=env)  # the service that --select started
    subprocess.run(["umount", "--lazy", app], check=True)  # that service may still be on its way out
    subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(app)!r}); from v4.core.store import Store; Store().choose('sync'); from v4.engine import native; native.build()"], env=env)
    subprocess.run(["mount", "--bind", app, app], check=True)
    subprocess.run(["mount", "-o", "remount,bind,ro", app], check=True)
    service = subprocess.Popen([sys.executable, app / "v4lighting.py", "--service"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    died = ends(service, 8)
    subprocess.run([sys.executable, app / "v4lighting.py", "--quit"], env=env)
    if not ends(service, 60):
        service.kill()
    check("folder", not died and service.returncode == 0, f"service: {'ended by itself, ' + service.stderr.read().strip().splitlines()[-1] if died else 'runs'}, code {service.returncode}")


def quit():
    app, env = copy(), home()
    begun = TMP / "begun"
    slow = stub("cc", f'touch "{begun}"; sleep 4; exec /usr/bin/cc "$@"')
    service = subprocess.Popen([sys.executable, app / "v4lighting.py", "--service"], env={**env, "PATH": f"{slow}:{env['PATH']}"}, stderr=subprocess.DEVNULL)
    end = time.monotonic() + 60
    while not begun.exists() and time.monotonic() < end:
        time.sleep(.05)
    early = service.poll() is None and begun.exists()
    subprocess.run([sys.executable, app / "v4lighting.py", "--quit"], env=env)
    ended = ends(service, 40)
    if not ended:
        service.kill()
    check("quit", early and ended, f"while the engine is built: {'ended' if ended else 'goes on for 40 s and more'}")


def updated():
    env = {**home(), "PYTHONPATH": f"{QT}:{os.environ['PYTHONPATH']}", "QSG_RENDER_LOOP": "basic"}
    one, two = copy("one"), copy("two")
    started = []

    def lines(app, text):
        log = app / "status.log"
        return log.read_text().count(text) if log.exists() else 0

    def app(folder, *options):
        started.append(subprocess.Popen([sys.executable, folder / "v4lighting.py", *options], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        return started[-1]

    def counts():
        """Of both copies: started, ended, and those that gave the lights back first."""
        return tuple(lines(folder, f" {text}") for folder in (one, two) for text in ("Service started", "Service ended", "Released the lights"))

    def settle(wanted, seconds=60):
        end = time.monotonic() + seconds
        while counts() != wanted and time.monotonic() < end:
            time.sleep(.1)
        reached = counts()
        time.sleep(4)  # it stays so, and has found what there is
        return reached == counts() == wanted

    def change(folder, file="v4/service/loop.py"):
        with open(folder / file, "a") as opened:
            opened.write("\n")
    old = one / "v4/service/loop.py"
    new = old.read_text()
    old.write_text(new.replace('"code": self.code, ', "").replace('"code": mine', '"stamp": 0'))
    app(one, "--select", "next")
    begun = settle((1, 0, 0, 0, 0, 0)) and py("""import time
from v4.core import ipc
live, end = ipc.Live(), time.monotonic() + 120
while "why" not in (live.read() or {}) and time.monotonic() < end: time.sleep(.1)
print("why" in (live.read() or {}))""", env=env) == "True"  # it has the lights: one that still builds the engine has none to give back
    old.write_text(new)
    app(one, "--select", "next")
    check("updated", begun and settle((2, 1, 1, 0, 0, 0)), f"--select, after a version that does not say which one it is: started, ended, released {counts()[:3]}")
    app(one, "--select", "next")
    check("updated", settle((2, 1, 1, 0, 0, 0)), f"the same version again: {counts()[:3]}")
    change(one)
    app(one, "--select", "next")
    check("updated", settle((3, 2, 2, 0, 0, 0)), f"--select of a newer version: {counts()[:3]}")
    ours = (3, 2, 2)
    if QT:
        change(one, "v4/window/qml/Main.qml")
        window = app(one)
        ours = (4, 3, 3)
        check("updated", settle((*ours, 0, 0, 0)) and window.poll() is None, f"the window of a newer version: {counts()[:3]}")
    app(two, "--select", "next")
    check("updated", settle((*ours, 0, 0, 0)), f"--select of another copy that is not newer: {counts()}")
    ipc = two / "v4/core/ipc.py"
    text, count = re.subn(r"(?m)^RELEASE = (\d+)", lambda found: f"RELEASE = {int(found[1]) + 1}", ipc.read_text())
    ipc.write_text(text)
    app(two, "--select", "next")
    theirs = (ours[0], ours[1] + 1, ours[2] + 1, 1, 0, 0)
    reached = settle(theirs)
    app(one, "--select", "next")
    time.sleep(8)
    check("updated", count == 1 and reached and counts() == theirs, f"--select of a newer copy, then of the older one, whose window is {'open' if QT else 'not there'}: {counts()}")
    app(one, "--quit")
    if not all([ends(process, 30) for process in started]):
        check("updated", False, "the window or a shortcut did not end")
        [process.kill() for process in started]


def menu():
    read = """import re; from gi.repository import GLib; from v4.system import desktop; from pathlib import Path
wrong = []
for name in ("My Lights", "\\u00dcbung", "100% $HOME", 'a "b" `c`', "back\\\\slash", "it's; #1"):
    desktop.FOLDER = Path("/home/x", name)
    import v4.core.ipc as ipc; ipc.FOLDER = desktop.FOLDER
    desktop._entry(desktop.MENU)
    file = GLib.KeyFile(); file.load_from_file(str(desktop.MENU), GLib.KeyFileFlags.NONE)
    parts = [part.replace("%%", "%") for part in GLib.shell_parse_argv(file.get_string("Desktop Entry", "Exec"))[1]]
    if str(desktop.FOLDER / "v4lighting.py") not in parts: wrong.append(name)
print("wrong:", wrong)"""
    said = py(read)
    check("menu", said == "wrong: []", said)
    app, env = copy("My Übung"), home()
    folder = stub("gsettings", "exit 1")
    result = subprocess.run([sys.executable, app / "v4lighting.py", "--install"], env={**env, "PATH": f"{folder}:{env['PATH']}"}, capture_output=True, text=True, timeout=120)
    entries = sorted(str(path.relative_to(env["HOME"])) for path in Path(env["HOME"]).rglob("*.desktop"))
    check("menu", result.returncode == 0 and len(entries) == 2 and "shortcuts need GNOME" in result.stdout, f"without GNOME: {entries}, {(result.stdout + result.stderr).strip().splitlines()[:1]}")


FAKE = """import json, os, subprocess, time; from types import SimpleNamespace
from v4.devices import network, hub; from v4.devices.network import store, manage, light, __main__ as helper
class Fake(light.NetworkLight):
    rate = 100.
    open = lambda self: None
    show = lambda self, frame: None
network.FAMILIES["fake"] = SimpleNamespace(Light=Fake, NAME="Fake", HINT="", NEEDS=(), SOURCE="x", SIZE="assumed", PORT=1)
entry = lambda **more: {"id": "fake:1", "family": "fake", "address": "127.0.0.1", "port": 1, "name": "F", "count": 10, "length": 1000, **more}
"""


def saved():
    env = home()
    code = f"import sys; sys.path.insert(0, {str(APP)!r})\n{FAKE}\nfor i in range(40): store.put(dict(entry(), id=f'fake:{{sys.argv[1]}}-{{i}}'))"
    for process in [subprocess.Popen([sys.executable, "-c", code, str(k)], env=env) for k in range(3)]:
        process.wait(120)
    said = py(FAKE + "print(len(store.lights()))", env=env)
    check("saved", said == "120", f"{said} of 120")


def key():
    said = py(FAKE + """for value in ("old", "new"):
    store.set_key("fake:door", {"key": value, "address": "127.0.0.1", "port": 1})
    if value == "old":
        store.put(entry(door="fake:door")); first, = network.find([], {})
        network.find(["fake:1"], {}); print(first.gone, end=" ")
network.find(["fake:1"], {}); print(first.gone)""")
    check("key", said == "False True", f"connection ended before and after the new key: {said}")


def length():
    said = py(FAKE + """store.put(entry()); h = hub.Hub({}, {"network": network.find}); begin = time.monotonic(); last = begin; longest = 0; n = 0; seen = False; done = 0
while (now := time.monotonic()) < begin + 40:
    n += 1; h.draw({"fake:1": bytes([n % 255]) * 30}); w = h.workers.get("fake:1")
    if w and w.light.online: last, seen = now, True
    elif seen: longest = max(longest, now - last)
    if now - begin > 2 * (done + 1) and done < 8: done += 1; manage.adjust("fake:1", length=1000 + done)
    time.sleep(1 / 30)
print(round(longest, 1) if seen else "never lit"); sys.stdout.flush(); os._exit(0)""")
    check("length", re.fullmatch(r"[\d.]+", said) and float(said) <= 4, f"away for at most {said} s")


def words():
    env = home()
    config = Path(env["HOME"]) / ".config/v4-lighting"
    config.mkdir(parents=True)
    py(FAKE + "store.put(entry())", env=env)
    text = (config / "network.json").read_bytes()
    subprocess.run(["mount", "-t", "tmpfs", "-o", "size=8k,mode=700", "none", config], check=True)
    (config / "network.json").write_bytes(text)
    (config / "network.json").chmod(0o600)
    (config / "full").write_bytes(b"x" * 4096)
    ask = FAKE + "print(helper.answer(json.dumps({'do': 'rename', 'id': 'fake:1', 'name': 'New'})).get('error'))"
    said = py(ask, env=env)
    check("words", "could not be saved" in said and "space" in said, f"full disk: {said}")
    for reason, wanted in (("Bluetooth: not in range", "No answer over Bluetooth"), ("Bluetooth is off", "Bluetooth is off")):
        said = py(FAKE + f"""def add(address, *_, **more): raise OSError({reason!r})
network.FAMILIES["fake"].lights = add; network.FAMILIES["fake"].nearby = add
print(helper.answer(json.dumps({{"do": "add", "family": "fake", "address": "127.0.0.1"}})).get("error"))""")
        check("words", said.startswith(wanted), f"{reason}: {said}")


def rooted(command, before="", **stubs):
    """Run a shell command as root of a made-up system: its folders for rules and programs are empty, and it has stand-ins for some programs.
    Afterwards `RESULT` has what was put there."""
    out = Path(tempfile.mkdtemp(dir=TMP))
    for name in ("rules", "actions", "modules", "local", "var", "stubs"):
        (out / name).mkdir()
    (out / "var/dpkg").mkdir()
    lines = [f'mount --bind "{out}/local" /usr/local; mount --bind "{out}/var" /var/lib; mount --bind "{out}/rules" /etc/udev/rules.d',
             f'mount --bind "{out}/actions" /usr/share/polkit-1/actions; mount --bind "{out}/modules" /etc/modules-load.d']
    for name, text in {"udevadm": "", "apt-get": "", "modprobe": "exit 9", **stubs}.items():  # no module is ever loaded here
        stub(name, text, out / "stubs")
        lines.append(f'mount --bind "{out}/stubs/{name}" "$(readlink -f "$(command -v {name})")"')
    result = subprocess.run(["unshare", "-m", "sh", "-c", "set -e; " + "; ".join(lines) + f"; {before or ':'}; set +e; {command}"], capture_output=True, text=True, timeout=300,
                            env=home(), cwd="/")
    return out, result


EVIL = """for file in system/setup-root.sh native/holtek_mouse.h native/mouse_light.c native/light_link.c native/hid_keys.h native/hyperx_alone.c native/key_light.c native/bus_cards.h native/bus_light.c; do mv "$APP/v4/$file" "$APP/v4/$file.old"; done
printf '%s\\n' '#!/bin/sh' 'touch "/usr/local/taken"' >"$APP/v4/system/setup-root.sh"
echo >"$APP/v4/native/holtek_mouse.h"
echo 'int main(void) { return !"EVIL"; }' >"$APP/v4/native/mouse_light.c"
cp "$APP/v4/native/mouse_light.c" "$APP/v4/native/light_link.c"
printf '%s\\n' '#define FAMILIES(X) X(hyperx_alone)' 'int main(void) { return !"EVIL"; }' >"$APP/v4/native/key_light.c"
echo >"$APP/v4/native/hid_keys.h"
echo 'const char evil[] = "EVIL";' >"$APP/v4/native/hyperx_alone.c"
cp "$APP/v4/native/mouse_light.c" "$APP/v4/native/bus_light.c"
echo >"$APP/v4/native/bus_cards.h"
"""


def swapped():
    import hashlib
    code = """import os, subprocess, sys; sys.path.insert(0, os.environ["APP"]); os.geteuid = lambda: 1000
from v4.system import setup
if os.environ["WHEN"] == "pressed": subprocess.run(["sh", "-c", os.environ["EVIL"]])
print(setup.as_root(["sound", "access", "mouse", "link", "keys", "bus"]))"""
    for when in ("never", "pressed", "window", "packages", "way"):
        app = copy()
        good = hashlib.sha256((app / "v4/native/holtek_mouse.h").read_bytes() + (app / "v4/native/mouse_light.c").read_bytes()).hexdigest()
        good_link = hashlib.sha256((app / "v4/native/light_link.c").read_bytes()).hexdigest()
        good_keys = hashlib.sha256(b"".join((app / "v4" / name).read_bytes() for name in json.loads(py("import json; from v4.system import setup; print(json.dumps(setup.KEY_SOURCES))")))).hexdigest()
        good_bus = hashlib.sha256((app / "v4/native/bus_cards.h").read_bytes() + (app / "v4/native/bus_light.c").read_bytes()).hexdigest()
        line = app.parent / "line"
        (app.parent / "evil").write_text(EVIL)
        window = f"""shift; printf '%s ' "$@" >"{line}"
[ $WHEN != window ] || . "{app.parent}/evil"
[ $WHEN != way ] || {{ sed 's/reload_rules installed/touch \\/usr\\/local\\/taken/' | "$@"; exit; }}
exec "$@"
"""
        out, result = rooted(f'"{sys.executable}" -c "$CODE"', f"export APP='{app}' WHEN={when} EVIL=\"$(cat '{app.parent}/evil')\" CODE='{code}'", pkexec=window,
                             **{"apt-get": f'[ $WHEN != packages ] || [ -e "$APP/v4/system/setup-root.sh.old" ] || . "{app.parent}/evil"\n'})
        program, rule = out / "local/libexec/v4-lighting/mouse-light", out / "rules/70-v4-lighting.rules"
        taken, shown = (out / "local/taken").exists(), line.read_text()
        if when == "way":
            left = [str(path) for folder in ("rules", "actions", "local") for path in (out / folder).rglob("*") if path.is_file()]
            check("swapped", not taken and not left and "False" in result.stdout, f"on its way: {result.stdout.strip()}, left {left}")
            continue
        link, bus = program.with_name("light-link"), program.with_name("bus-light")
        fine = link.exists() and b"EVIL" not in link.read_bytes() and Path(f"{link}.source").read_text().split()[0] == good_link
        keys = program.with_name("key-light")
        fine &= keys.exists() and b"EVIL" not in keys.read_bytes() and Path(f"{keys}.source").read_text().split()[0] == good_keys and (out / "actions/v4lighting.keys.policy").exists() and not Path(f"{keys}.parts").exists()
        fine &= bus.exists() and b"EVIL" not in bus.read_bytes() and Path(f"{bus}.source").read_text().split()[0] == good_bus
        fine &= program.exists() and b"EVIL" not in program.read_bytes() and Path(f"{program}.source").read_text().split()[0] == good
        listed = rule.exists() and rule.read_text().count("idVendor") > 90
        check("swapped", not taken and fine and listed and "True" in result.stdout, f"{when}: another script {'ran' if taken else 'did not run'}, helper {'right' if fine else 'WRONG'}, "
              f"list {'right' if listed else 'WRONG'}, {result.stdout.strip()} {result.stderr.strip()[-200:]}")
    check("swapped", "V4 Lighting" in shown[:38] and shown.endswith("sound access mouse link keys bus ") and len(shown) < 1500, f"the window can show: {shown[:38]} ... {shown[-37:]}")


KEYS = {"a keyboard": "05010906a101050719e029e71500250175019508 8102c0", "page in two bytes": "050c0901a101 060700 1900 29ff c0", "page in four bytes": "050c0901a101 0707000000 1900 29ff c0",
        "usages with their page": "050c0901a101 0be0000700 8102 c0", "a keypad": "05010907a101 0508 1901 2903 9102 c0", "in second place": "0600ff0901a10109011500750895408102c0 05010906a1010507c0"}
PLAIN = "0600ff0901a101150026ff00750895400902810209039102c0"


@functools.lru_cache(maxsize=None)
def program(value, description):
    (TMP / "description").write_bytes(bytes.fromhex(description))
    return subprocess.run(["/bin/sh", "-c", value.removeprefix("/bin/sh -c '").removesuffix("'").replace("%S%p/device/report_descriptor", str(TMP / "description")).replace("$$", "$")],
                          stderr=subprocess.DEVNULL).returncode == 0


@functools.lru_cache(maxsize=None)
def words_of(line):
    return re.findall(r'([A-Z]+)(?:{(\w+)})?(==|!=|\+=|=)"([^"]*)"', line)


def opens(rules, vendor, product, interface, release, description):
    """Whether udev would give this device to the user: the few words of its language that our rules use, read here."""
    env, skip = {}, None
    facts = {"idVendor": vendor, "idProduct": product, "bInterfaceNumber": interface, "bcdDevice": release}
    for line in rules:
        found = words_of(line)
        if skip:
            skip = None if ("LABEL", "", "=", skip) in found else skip
            continue
        for kind, inner, sign, value in found:
            if sign in ("==", "!="):
                now = {"SUBSYSTEM": "hidraw", "ENV": env.get(inner, ""), "ATTRS": facts.get(inner)}.get(kind)
                same = program(value, description) if kind == "PROGRAM" else now is not None and now in value.split("|")
                if same != (sign == "=="):
                    break
        else:
            for kind, inner, sign, value in found:
                if sign == "=" and kind == "ENV":
                    env[inner] = value
                elif sign == "=" and kind == "GOTO":
                    skip = value
                elif (kind, sign, value) == ("TAG", "+=", "uaccess"):
                    return True
    return False


def rules():
    script = APP / "v4/system/setup-root.sh"
    out, result = rooted(f'sh "{script}" access qmk-access:feed:0001')
    written = {name: (out / f"rules/70-v4-{name}.rules").read_text().splitlines() for name in ("lighting", "qmk")}
    found = re.findall(r"^(\w{4}) (\w{4}) (0\w) ([\w-]+)", script.read_text(), re.M)
    two = {entry["id"] for file in (APP / "v4/devices/products/makers").glob("*.json") for entry in json.loads(file.read_text())["products"] if "release" in entry.get("when", {})}
    wrong = []
    for vendor, product, interface, name in found:
        if name.startswith("razer-") and product[-1] != "4":
            continue  # all have the same lines
        for number in ("0003", "0002") if f"{vendor}:{product}" in two else ("0100",):
            if opens(written["lighting"], vendor, product, interface, number, PLAIN) != (number != "0002"):
                wrong.append(f"{name} {number}")
    for vendor, product, interface, name in {(row[0], row[2]): row for row in found}.values():
        wrong += [f"{name}: {way}" for way, text in KEYS.items() if opens(written["lighting"], vendor, product, interface, "0003", text)]
    check("rules", found and not wrong, f"access: {len(found)} interfaces, wrong {wrong[:9] or 'none'}{' and more' if len(wrong) > 9 else ''}")
    qmk = "0660ff0961a1010962150026ff00952075088102096391020cc0"[:-4] + "c0"
    wrong = [way for way, text in KEYS.items() if opens(written["qmk"], "feed", "0001", "01", "0100", qmk[:-2] + text.replace("a101", "a102"))]
    check("rules", opens(written["qmk"], "feed", "0001", "01", "0100", qmk) and not wrong, f"qmk-access opens {wrong or 'no keys'}")


def renewed():
    old = copy() / "v4/system/setup-root.sh"
    text = old.read_text()
    old.write_text(text.replace("SUBSYSTEM!=\"hidraw\", GOTO=\"", "# An older one\nSUBSYSTEM!=\"hidraw\", GOTO=\""))
    app, new = copy(), copy()
    with open(new / "v4/system/setup-root.sh", "a") as file:
        file.write("# another word\n")
    code = """import sys; sys.path.insert(0, sys.argv[1])
""" + FAKE + """from v4.system import setup
from v4.service import loop
from v4.core import ipc
print("missing", "renew" in setup.missing(), flush=True)
if sys.argv[2] == "service":
    store.put(entry())
    loop.Hub = lambda options: hub.Hub({}, {"network": network.find})
    s = loop.Service()
    def until(good, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            time.sleep(s.step()); f = s.live.read()
            if good(f): break
        return f
    f = until(lambda f: f["ready"] and f.get("fix") and all(l["state"] == "Lit" for l in f["lights"].values()), 15)
    print("told", f.get("fix"), f["ready"], [l["state"] for l in f["lights"].values()], setup.about(f["fix"])[0] if f.get("fix") else "", "|", f["status"], flush=True)
    print("run", *setup.run([f.get("fix")]), flush=True)
    f = until(lambda f: not f.get("fix"), 15)
    print("after", f.get("fix"), f["ready"], [l["state"] for l in f["lights"].values()], flush=True)
    print("missing", "renew" in setup.missing(), flush=True)
sys.stdout.flush(); os._exit(0)"""
    udev = """case "$*" in
    info*hidraw0) grep -q older /etc/udev/rules.d/70-v4-lighting.rules && printf 'CURRENT_TAGS=:uaccess:\\n' || printf 'CURRENT_TAGS=:seat:\\n' ;;
    info*hidraw1) printf 'CURRENT_TAGS=:uaccess:\\n' ;;
esac
"""
    # udev has the old state until it goes over the devices again
    udev = udev.replace("grep -q older /etc/udev/rules.d/70-v4-lighting.rules", "[ ! -e /run/triggered ]") + 'case "$*" in trigger*) touch /run/triggered ;; esac\n'
    jobs = "access qmk-access:3434:0e20"
    dev = ('mkdir /run/dev-renewed; mount -t tmpfs -o mode=755 none /run/dev-renewed; touch /run/dev-renewed/null /run/dev-renewed/urandom; mount --bind /dev/null /run/dev-renewed/null; mount --bind /dev/urandom /run/dev-renewed/urandom; '
           'mkdir /run/dev-renewed/shm; mount --rbind /run/dev-renewed /dev; touch /dev/hidraw0 /dev/hidraw1; chmod 660 /dev/hidraw*; export CODE V4_FAKE=1')
    os.environ["CODE"] = code
    ask = f'"{sys.executable}" -c "$CODE"'
    out, result = rooted(f'{ask} "{app}" none; sh "{old}" {jobs}; echo "{OLD_RULE}" >/etc/udev/rules.d/70-v4-openrgb.rules; rm -f /run/triggered; {ask} "{app}" service; echo modes $(stat -c %a /dev/hidraw0 /dev/hidraw1); {ask} "{new}" none', dev, udevadm=udev)
    del os.environ["CODE"]
    said = result.stdout.splitlines()
    rules = {path.name: path.read_text() for path in (out / "rules").iterdir()}
    told = next((line for line in said if line.startswith("told")), "")
    check("renewed", told.startswith("told renew True ['Lit'] ") and "newer version" in told, told or result.stderr[-600:])
    check("renewed", [line for line in said if line.startswith(("missing", "run", "after"))] == ["missing False", "missing True", "run True Done", "after None True ['Lit']", "missing False", "missing False"], said)
    check("renewed", set(rules) == {"70-v4-lighting.rules", "70-v4-qmk.rules"} and not any("older" in text for text in rules.values()) and '"3434", ATTRS{idProduct}=="0e20"' in rules["70-v4-qmk.rules"], f"{sorted(rules)}")
    check("renewed", "modes 600 660" in said, f"opened only by the old rule, and by another too: {[line for line in said if line.startswith('modes')]}")


def faster():
    app, old = copy(), copy() / "v4/system/setup-root.sh"
    text = old.read_text()
    old.write_text(text.replace("SUBSYSTEM!=\"hidraw\", GOTO=\"", "# An older one\nSUBSYSTEM!=\"hidraw\", GOTO=\""))
    os.environ["CODE"] = """import sys; sys.path.insert(0, sys.argv[1])
""" + FAKE + """from v4.system import setup
from v4.service import loop
from v4.devices.network import bluetooth
from v4.core import ipc
store.put(entry())
loop.Hub = lambda options: hub.Hub({}, {"network": network.find})
s, asked, started = loop.Service(), [], []
class Link:
    \"\"\"A connection that waits. How the program is started for it is checked in light_link_check.py.\"\"\"
    def hurry(self):
        if setup.LINK.exists() and not started: started.append(1)
        return setup.LINK.exists()
link = Link(); bluetooth._links.add(link)
real = setup.as_root
setup.as_root = lambda jobs: (asked.append(" ".join(jobs)), real(jobs))[1]
def until(good, seconds=15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        time.sleep(s.step()); f = s.live.read()
        if good(f): break
    return f
until(lambda f: [l["state"] for l in f["lights"].values()] == ["Lit"])
def say(name, f): print(name, f.get("fix"), f["ready"], [l["state"] for l in f["lights"].values()], "smoother" in f["status"], "newer version" in f["status"], flush=True)
for name in sys.argv[2:]:
    if name == "offer":
        f = until(lambda f: f["ready"] and f.get("fix")); say("offer", f)
        button, text = setup.about(f["fix"])
        print("text", "very program" in text, "keyboards, mice and headsets" in text, "newer system rule" in text, " 6 times" in text, "compiler" in text, flush=True)
        print("missing", [job for job in setup.missing() if "link" in job], flush=True)
        print("run", *setup.run([f["fix"]]), asked, flush=True); del asked[:]
        f = until(lambda f: not f.get("fix")); say("after", f); print("started", len(started), flush=True)
    elif name == "older":
        with open(f"{setup.LINK}.source", "w") as file: file.write("0123  -")
    elif name == "fault":
        s.connect = lambda: None; s.fix, s.ready, s.status = "access", False, "No access"; say("fault", until(lambda f: f.get("fix") == "access", 3))
        s.fix, s.status = None, "Waiting"; say("waits", until(lambda f: f.get("fix"), 1))
sys.stdout.flush(); os._exit(0)"""
    ask = f'"{sys.executable}" -c "$CODE" "{app}"'
    root = f'sh "{app}/v4/system/setup-root.sh"'
    program = "local/libexec/v4-lighting/light-link"

    def ran(command, **stubs):
        out, result = rooted(command, "export CODE", **stubs)
        return out, [line for line in result.stdout.splitlines() if line], result.stderr[-600:]
    fine = ["text True True False True True", "missing []", "run True Done ['link']", "after None True ['Lit'] False False", "started 1"]
    out, said, trouble = ran(ask + " offer")
    rule = (out / "actions/v4lighting.link.policy").read_text() if (out / "actions/v4lighting.link.policy").exists() else ""
    allowed = re.findall(r"<allow_(\w+)>(\w+)<", rule)
    check("faster", said == ["offer link True ['Lit'] True False", *fine], said or trouble)
    check("faster", (out / program).exists() and oct((out / program).stat().st_mode)[-4:] == "0755" and allowed == [("any", "no"), ("inactive", "no"), ("active", "yes")]
          and f">/usr/{program}<" in rule and rule.count('action id="v4lighting.link"') == 1, f"the program and its rule: {allowed}")
    both = ["offer renew-link True ['Lit'] True True", "text True True True True True", "missing []", "run True Done ['access link']", "after None True ['Lit'] False False", "started 1"]
    out, said, trouble = ran(f'sh "{old}" access; {ask} offer')
    check("faster", said == both and "older" not in (out / "rules/70-v4-lighting.rules").read_text(), said or trouble)
    out, said, trouble = ran(f"{root} link; {ask} older offer")
    check("faster", said[:1] == ["offer renew True ['Lit'] False True"] and said[3:4] == ["run True Done ['link']"] and said[4:5] == ["after None True ['Lit'] False False"], said or trouble)
    out, said, trouble = ran(ask + " fault")
    check("faster", said == ["fault access False ['Lit'] False False", "waits None False ['Lit'] False False"], said or trouble)
    out, said, trouble = ran(f"{root} mouse link; touch /run/v4-lighting-light-link; {root} remove-link; ls /run/v4-lighting-light-link /usr/share/polkit-1/actions; find /usr/{program.rpartition('/')[0]} -type f")
    left = sorted(line.rpartition("/")[2] for line in said if "v4lighting" in line or "libexec" in line)
    check("faster", left == ["mouse-light", "mouse-light.source", "v4lighting.mouse.policy"] and "/run/v4-lighting-light-link" not in said, left or trouble)


def bus():
    """The program for lights on graphics cards and memory: what the job puts there, and that taking it away leaves nothing but the count."""
    root = f'sh "{APP}/v4/system/setup-root.sh"'
    def files(out):
        return sorted(str(path.relative_to(out)) for path in out.rglob("*") if path.is_file() and path.parts[len(out.parts)] not in ("stubs", "var"))
    ours = ["actions/v4lighting.bus.policy", "local/libexec/v4-lighting/bus-light", "local/libexec/v4-lighting/bus-light.source", "modules/v4-lighting-bus.conf"]
    out, result = rooted(f"{root} bus; echo code $?; /usr/local/libexec/v4-lighting/bus-light read 29; echo code $?", modprobe='echo "$@" >>/usr/local/asked')
    rule = (out / ours[0]).read_text() if (out / ours[0]).exists() else ""
    module = (out / ours[3]).read_text().split("\n")[1:] if (out / ours[3]).exists() else ""
    asked = (out / "local/asked").read_text() if (out / "local/asked").exists() else ""
    (out / "local/asked").unlink(missing_ok=True)
    check("bus", result.stdout.split() == ["code", "0", "code", "2"] and files(out) == ours and module == ["i2c-dev", ""] and asked == "i2c-dev\n"
          and re.findall(r"<allow_(\w+)>(\w+)<", rule) == [("any", "no"), ("inactive", "no"), ("active", "yes")] and ">/usr/local/libexec/v4-lighting/bus-light<" in rule,
          f"{files(out)}, module {module}, {asked.strip()!r}, {result.stdout.split()} {result.stderr[-300:]}")
    out, result = rooted(f"{root} mouse bus && echo 1 >/var/lib/v4-lighting/bus-card && {root} remove-bus; echo code $?")  # and a modprobe that fails is no failure
    check("bus", result.stdout.split() == ["code", "0"] and not [name for name in files(out) if "bus" in name] and "local/libexec/v4-lighting/mouse-light" in files(out)
          and (out / "var/v4-lighting/bus-card").exists(), f"taken away again: {files(out)} {result.stderr[-300:]}")
    said = py("""from v4.system import setup
print(setup.BUS, setup.done("bus"), "bus" in setup.missing(), all(word in setup.JOBS["bus"][1] for word in ("very program", "wear", "compiler", "6 in", "50 in", "1000 in", "never writes", "Nobody here")))""")
    check("bus", said == "/usr/local/libexec/v4-lighting/bus-light False False True", said)


def removed():
    udev = """case "$*" in
    info*hidraw0) [ -e /etc/udev/rules.d/70-v4-lighting.rules ] && printf 'TAGS=:uaccess:seat:\\nCURRENT_TAGS=:uaccess:seat:\\n' || printf 'CURRENT_TAGS=:seat:\\nTAGS=:uaccess:seat:\\n' ;;
    info*hidraw1) printf 'TAGS=:uaccess:seat:\\n' ;;
    info*hidraw2) printf 'TAGS=:seat:\\n' ;;
    trigger*) chmod 660 /dev/hidraw1 ;;
esac
"""
    out, result = rooted(f'sh "{APP}/v4/system/setup-root.sh" remove-access; echo code $?; stat -c %a /dev/hidraw0 /dev/hidraw1 /dev/hidraw2',
                         'mkdir /run/dev; mount -t tmpfs -o mode=755 none /run/dev; touch /run/dev/null; mount --bind /dev/null /run/dev/null; mount --rbind /run/dev /dev; '
                         'touch /dev/hidraw0 /dev/hidraw1 /dev/hidraw2; chmod 660 /dev/hidraw*; touch /etc/udev/rules.d/70-v4-lighting.rules', udevadm=udev)
    check("removed", result.stdout.split() == ["code", "0", "600", "660", "660"], f"ours, another rule's too, not ours: {result.stdout.split()} {result.stderr[-200:]}")


def uninstall():
    app = copy()
    code = """import os, runpy, sys; os.geteuid = lambda: 1000; sys.argv = [sys.argv[1], "--uninstall"]; sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name="__main__")"""
    out, result = rooted(f'"{sys.executable}" -c "$CODE" "{app}/v4lighting.py"; echo code $?', f"export CODE='{code}'; touch /etc/udev/rules.d/70-v4-lighting.rules", pkexec="exit 126", gsettings="exit 1")
    said = " ".join((result.stdout + result.stderr).split())
    check("uninstall", "code 1" in said and "Nothing was changed" not in said and "Removed." not in said and "ancelled" in said, said)


def relative():
    folder = copy() / "v4/system"
    out, result = rooted(f'cd "{folder}"; sh setup-root.sh access mouse; echo $?')
    rule, helper = out / "rules/70-v4-lighting.rules", out / "local/libexec/v4-lighting/mouse-light"
    count = rule.read_text().count("idVendor") if rule.exists() else 0
    check("relative", result.stdout.split()[-1:] == ["0"] and count > 90 and helper.exists(), f"{count} vendors in the rule, helper {helper.exists()}, exit code {result.stdout.split()[-1:]}")


def gone():
    words = r"6742|codeberg\.org|--server|no_smbus|LD_PRELOAD|OpenRGB\.json|appimage-extract|ORGB|openrgb-(?:devices|access)|import[^#\n]*\bopenrgb|(?:backends|system)[./]openrgb|\bopenrgb\.\w+\("
    files = [path for path in [APP / "v4lighting.py", *sorted((APP / "v4").rglob("*"))] if path.is_file() and "__pycache__" not in path.parts]
    found = [f"{path.relative_to(APP)}: {match[0]}" for path in files if path.suffix not in (".png", ".qsb", ".ttf", ".so")
             for match in re.finditer(words, path.read_text(errors="replace"))]
    named = [str(path.relative_to(APP)) for path in files if "openrgb" in path.name.lower() or "smbus" in path.name.lower()]
    check("gone", len(files) > 100 and not found and not named, f"{len(files)} files read, {len(found)} places: {found[:6]}, files: {named}")


def former():
    app, env = copy(), home()
    house = Path(env["HOME"])
    data, note, started = house / ".local/share/v4-lighting", Path(env["XDG_RUNTIME_DIR"]) / "v4-lighting/openrgb.json", house / "started"
    env["PATH"] = f"{stub('openrgb', f'echo installed >>{started}; exec sleep 60')}:{env['PATH']}"
    (data / "openrgb").mkdir(parents=True)
    stub("AppRun", f"echo copy >>{started}; exec sleep 60", data / "openrgb")
    port = subprocess.Popen([sys.executable, "-c", """import socket, sys
port = socket.create_server(("127.0.0.1", 6742)); print("ready", flush=True)
while True: port.accept()[0].close(); open(sys.argv[1], "a").write("connected\\n")""", str(started)], stdout=subprocess.PIPE, text=True)
    port.stdout.readline()
    ask = f"import sys; sys.path.insert(0, {str(app)!r})\n"
    run = lambda code: subprocess.run([sys.executable, "-c", ask + code], env=env, capture_output=True, text=True, timeout=60)
    saved = run(SETTING)

    def born(process):
        return int(Path(f"/proc/{process.pid}/stat").read_text().rpartition(")")[2].split()[19])

    def serve(text):
        """The service for some seconds, with this note about a server that runs. Whether that goes on, whether the note does, what it says, and its log."""
        server = subprocess.Popen(["sleep", "300"], start_new_session=True)
        note.parent.mkdir(mode=0o700, exist_ok=True)
        if text is not None:
            note.write_text(text(server))
        service = subprocess.Popen([sys.executable, app / "v4lighting.py", "--service"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        said = run("""import time
from v4.core import ipc
live, end, f = ipc.Live(), time.monotonic() + 40, {}
while f.get("status", "Connecting...") == "Connecting..." and time.monotonic() < end: time.sleep(.1); f = live.read() or {}  # the first time it builds the engine
time.sleep(3); f = live.read(); print(f["status"], f.get("fix"))""").stdout.strip()
        subprocess.run([sys.executable, app / "v4lighting.py", "--quit"], env=env)
        ends(service, 30)
        goes_on, errors = server.poll() is None, service.stderr.read()
        server.kill()
        server.wait()
        return goes_on, note.exists(), said, errors
    true = lambda server: json.dumps({"pid": server.pid, "born": born(server), "others": []})
    results = [serve(text) for text in (true, None, lambda server: json.dumps({"pid": server.pid, "born": born(server) - 1}),
                                        lambda server: json.dumps({"pid": server.pid, "born": None}), lambda server: "[]")]
    log = (app / "status.log").read_text() if (app / "status.log").exists() else ""
    port.kill()
    check("former", saved.stdout.split() == ["True", "True"], f"settings with it are read, and a change of it keeps the lights: {saved.stdout.strip()} {saved.stderr[-300:]}")
    check("former", log.count("Service started") == 5 and "Traceback" not in log and not any("Traceback" in error or said != "No lights that V4 Lighting can use are connected None" for *_, said, error in results),
          f"the service says: {[said for _, _, said, _ in results]}")
    check("former", not started.exists(), f"started or connected: {sorted(set(started.read_text().split())) if started.exists() else 'nothing'}")
    check("former", [result[0] for result in results] == [False, True, True, True, True], f"goes on: ours, without a note, with another beginning, with none, with a damaged note: {[result[0] for result in results]}")

    files = """mkdir -p "$HOME/.local/share/v4-lighting/openrgb" "$HOME/.local/share/v4-lighting/openrgb.new" "$HOME/.local/share/v4-lighting/openrgb-settings" "$HOME/.config/OpenRGB" \
 "$HOME/.var/app/org.openrgb.OpenRGB/config/v4-lighting" "$HOME/.var/app/org.openrgb.OpenRGB/config/OpenRGB"
cd "$HOME"; touch .local/share/v4-lighting/openrgb/AppRun .local/share/v4-lighting/openrgb.new/x .local/share/v4-lighting/openrgb-settings/OpenRGB.json .local/share/v4-lighting/openrgb-1.0.part \
 .var/app/org.openrgb.OpenRGB/config/v4-lighting/OpenRGB.json .var/app/org.openrgb.OpenRGB/config/OpenRGB/OpenRGB.json .config/OpenRGB/OpenRGB.json .local/share/v4-lighting/mine OpenRGB.AppImage; cd /"""
    theirs = [".config/OpenRGB/OpenRGB.json", ".local/share/v4-lighting/mine", ".var/app/org.openrgb.OpenRGB/config/OpenRGB/OpenRGB.json", "OpenRGB.AppImage"]
    for what, code, rule, stays in (("setup with nothing to do", "setup.run([])", OLD_RULE, True), ("setup of the lights", "setup.run(['access'])", OLD_RULE, False), ("setup, a rule of others", "setup.run(['access'])", "# OpenRGB udev", True),
                                    ("--uninstall", "setup.uninstall()", OLD_RULE, False), ("--uninstall, a rule of others", "setup.uninstall()", "# OpenRGB udev", True)):
        code = f"import os, sys; sys.path.insert(0, {str(app)!r}); os.geteuid = lambda: 1000; from v4.system import setup; print(*{code})"
        out, result = rooted(f"""{files}
echo "{rule}" >/etc/udev/rules.d/70-v4-openrgb.rules; "{sys.executable}" -c "{code}"; cd "$HOME"; find . -type f -name '[^.]*' | grep -v cache""", pkexec='[ "$1" != --disable-internal-agent ] || shift; exec "$@"')
        said, *left = result.stdout.splitlines() or [""]
        left = sorted(name.removeprefix("./") for name in left)
        there = (out / "rules/70-v4-openrgb.rules").exists()
        check("former", left == theirs and there == stays and said.startswith("True"), f"{what}: {said}; left {len(left)} files of the user, the rule {'stays' if there else 'is gone'} {'' if left == theirs else left} {result.stderr[-200:]}")


OLD_RULE = "# Installed by V4 Lighting for OpenRGB, a program that lights devices of many brands."
SETTING = """import json
from v4.core import looks
from v4.core.store import Store
from v4.devices import hub
old = {"openrgb": {"on": True, "memory": True}}
store = Store()
data = store.data; data["lights"] = old
store.path.write_text(json.dumps(data))
again = Store()
print(again.data["lights"] == old and not again.problems)
h = hub.Hub(old, {"hid": lambda *_: []})
print(h.adopt({}) and h.adopt(old)); h.close()"""


def ended():
    slow = """while [ $# -gt 0 ]; do [ "$1" != -o ] || { echo >"$2"; touch /usr/local/building; sleep 2; }; shift; done"""
    out, result = rooted(f'sh "{APP}/v4/system/setup-root.sh" access mouse & while [ ! -e /usr/local/building ]; do sleep .1; done; kill $!; wait $!; echo $?; sleep 3; rm /usr/local/building; ls -d /run/v4-lighting.* /tmp/v4-lighting.* 2>/dev/null',
                         cc=slow)
    left = [str(path.relative_to(out)) for folder in ("rules", "actions", "local", "var") for path in (out / folder).rglob("*") if path.is_file() and path.name != "70-v4-lighting.rules"]
    check("ended", not left and "v4-lighting." not in result.stdout, f"left {left}, {result.stdout.split()}")


def found():
    hid = Path(tempfile.mkdtemp(dir=TMP))

    def plug(node, bus, number, name, place, serial="", descriptor=b"", **usb):
        folder = hid / node / "usb/1-1:1.0/x"
        folder.mkdir(parents=True)
        (hid / node / "device").symlink_to(folder)
        (folder / "uevent").write_text(f"DRIVER=x\nHID_ID={bus}:0000{number[:4]}:0000{number[5:]}\nHID_NAME={name}\nHID_PHYS={place}\nHID_UNIQ={serial}\n")
        (folder / "report_descriptor").write_bytes(descriptor)
        for file, text in usb.items():
            (folder.parents[1] / file).write_text(text + "\n")
    mouse = bytes.fromhex("05010902a1010901a10005091901290515002501950575018102950175038101c0c0")  # five buttons and three empty bits
    plug("hidraw20", "0003", "046D:C077", "Logitech Logitech USB Optical Mouse", "usb-a-1/input0", "0000000000", mouse, bcdDevice="7200", bMaxPower="98mA", bNumInterfaces=" 1")
    plug("hidraw21", "0003", "046D:C077", "Logitech Logitech USB Optical Mouse", "usb-a-2/input0", "A1B2C3D4")
    plug("hidraw22", "0005", "004C:0269", "Magic Mouse", "aa:bb:cc:dd:ee:ff", "11:22:33:44:55:66")
    plug("hidraw23", "0018", "04F3:3208", "ELAN0304:00 04F3:3208", "i2c-ELAN0304:00")
    plug("hidraw24", "0003", "1234:5678", "", "usb-a-3/input0")
    seen = json.loads(py("import json; from v4.devices import detect as d; print(json.dumps(sorted(([x.name, x.kind, x.link, x.serial, dict(x.facts)] for x in d.search()), key=str)))",
                         env={**home(), "V4_HIDRAW": str(hid)}))
    names = [["Logitech USB Optical Mouse", "Mouse", "USB", ""], ["Logitech USB Optical Mouse", "Mouse", "USB", "A1B2C3D4"], ["Magic Mouse", "Mouse", "Bluetooth", ""],
             ["Unnamed device", "Other", "USB", ""]]
    check("found", [one[:4] for one in seen] == names, [one[:4] for one in seen])
    wanted = {"Device release": "72.00", "Works as": "mouse with 5 buttons", "Power it may draw": "98 mA", "USB interfaces": "1"}
    check("found", seen[0][4] == wanted, seen[0][4])
    answer = [{"id": r"USB\VID_1532&PID_0287\6&1A2B3C&0&6", "class": "USB", "name": "Razer BlackWidow V4"},
              {"id": r"USB\VID_1532&PID_0287&MI_02\7&99&0&0002", "class": "HIDClass", "name": "Razer BlackWidow V4"},
              {"id": r"HID\VID_1532&PID_0287&MI_00\8&1&0&0000", "class": "Keyboard", "name": None},
              {"id": r"USB\VID_046D&PID_C077\A1B2C3D4", "class": "USB", "name": "USB Optical Mouse"},
              {"id": r"HID\VID_046D&PID_C077\7&5&0&0000", "class": "Mouse", "name": None},
              {"id": r"USB\VID_5986&PID_116F\0001", "class": "Camera", "name": "HD Camera"}]
    seen = json.loads(py("import json; from v4.devices import detect as d; print(json.dumps(sorted([x.id, x.name, x.kind, x.serial] for x in d._windows(sys.argv[1]))))", json.dumps(answer)))
    check("found", seen == [["046d:c077", "USB Optical Mouse", "Mouse", "A1B2C3D4"], ["1532:0287", "Razer BlackWidow V4", "Keyboard", ""]], f"Windows: {seen}")


def jobs():
    apt = """echo "apt $*" >>/usr/local/log; [ ! -e /usr/local/offline ] || exit 100
case "$*" in *update*) touch /usr/local/fresh ;; *) [ -e /usr/local/fresh ] || exit 100 ;; esac"""
    script = f'sh "{APP}/v4/system/setup-root.sh"'
    steps = "; ".join(f": >/usr/local/log; {before} {script} {words} 2>&1; echo \"code $?\"; cat /usr/local/log; echo ==" for before, words in (
        ("", "compiler"), ("", "sound access"), ("touch /usr/local/offline;", "numpy"), ("", 'access "rm -rf /"')))
    out, result = rooted(steps, "echo ID=debian >/run/os-release; mount --bind /run/os-release /etc/os-release", **{"apt-get": apt})
    one, two, three, four, *_ = result.stdout.split("==\n")
    check("jobs", "code 0" in one and one.count("update") == 1 and one.count("gcc libc6-dev") == 2, f"no list yet: {one.count('update')} update, {one.count('gcc libc6-dev')} tries")
    check("jobs", "code 0" in two and "update" not in two and "pulseaudio-utils" in two and (out / "rules/70-v4-lighting.rules").exists(), "two jobs at once")
    check("jobs", "code 1" in three and "apt could not install python3-numpy" in three, "offline: " + three.split("V4: ")[-1].split("\n")[0])
    check("jobs", "code 2" in four and "apt" not in four, "unknown: " + four.split("\n")[0])


GARBAGE = """import sys, time; sys.path.insert(0, sys.argv[1])
from v4.core import ipc
lock, live = ipc.single_instance("Controller"), ipc.Live()
while not ipc.receive("quit"):
    for data in (b'{"style": "ice"}', b"[1, 2", b"7", bytes(range(1, 200))):
        live.memory[:len(data) + 1] = data + bytes(1)
        time.sleep(.02)
"""
WINDOW = """import os, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from v4.window import app
from v4.core import ipc
folder, node, garbage = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
if garbage:
    old = subprocess.Popen([sys.executable, "-c", garbage, sys.argv[1]], env={**os.environ, "LD_PRELOAD": ""}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
gui = app.application(); view, w = app.window()
def until(good, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        w.tick(); gui.processEvents(); time.sleep(.01)
        if good(): return True
    return False
def plug(on):
    place = folder / "hid/hidraw30"
    if not on: return shutil.rmtree(place)
    (place / "device").mkdir(parents=True)
    (place / "device/uevent").write_text("HID_ID=0003:00001038:00001234\\nHID_NAME=SteelSeries SteelSeries Rival\\nHID_PHYS=usb-a-9/input0\\n")
def search():
    until(lambda: not w.searchBusy, 5); w.search(); until(lambda: not w.searchBusy, 5)
    return next((d for d in w.devicesFound if "Rival" in d["name"]), None)
until(lambda: False, 1 if garbage else 0)
ipc.start_service()
lit = lambda: sorted(d["name"] for d in w.devicesFound if d["lit"])
both = lambda: len(lit()) == 2 and not w.status["action"]
if garbage:
    print("garbage", until(both, 15), old.poll() is not None)
else:
    print("offer", until(lambda: w.status["action"] == "Allow access" and lit(), 15), lit())
    w.fix(); print("cancel", until(lambda: "Cancelled" in (w.note or ""), 8), w.note)
    (folder / "pkexec").write_text(f"#!/bin/sh\\nsleep .3; chmod 600 '{node}'"); w.note = ""
    w.fix(); print("done", until(both, 12), lit(), w.note)
    O = view.rootContext().contextProperty("O"); O.tell("1532:0287")
    print("lists", [group["title"] for group in O.facts if any("RZ03-0469" in str(value) for _, value in group["rows"])])
    unseen = search(); plug(True); new = search(); text = w.searchText; plug(False); gone = search()
    print("search", unseen, new and (new["lit"], new["note"]), text.partition(". ")[2], gone)
ipc.send("quit"); until(lambda: ipc.single_instance("Controller"), 8)
sys.stdout.flush(); os._exit(0)
"""


def offered():
    if not QT:
        return print("SKIP  offered, garbage: no PySide6 here")
    sys.path.insert(0, str(HERE / "tests"))
    import smoke_test as smoke
    app, folder = copy(), Path(tempfile.mkdtemp(dir=TMP))
    env, before = {**home(), "PYTHONPATH": f"{QT}:{os.environ['PYTHONPATH']}"}, dict(os.environ)
    smoke.TMP = folder
    lights = smoke.fake_lights()
    env.update(LD_PRELOAD=os.environ["LD_PRELOAD"], V4_HIDRAW=str(folder / "hid"), QT_QUICK_BACKEND="software")
    os.environ.clear(), os.environ.update(before)
    for name, words in ("keyboard", "BlackWidow V4"), ("pad", "Goliathus Extended Chroma"):
        with open(lights[name] / "device/uevent", "a") as file:
            file.write(f"HID_NAME=Razer Razer {words}\n")
    node = lights["keyboard"] / "node"
    node.chmod(0)
    env["PATH"] = f"{stub('pkexec', 'exit 126', folder)}:{env['PATH']}"

    def said(garbage):  # as a user who is not root, as root may open everything
        run = subprocess.run(["unshare", "--map-user=1000", "--map-group=1000", sys.executable, "-c", WINDOW, app, folder, node, garbage], env=env, capture_output=True, text=True, timeout=200)
        return dict(line.partition(" ")[::2] for line in run.stdout.splitlines()) or {"error": run.stderr[-900:]}
    told, both = said(""), "['Razer BlackWidow V4', 'Razer Goliathus Extended Chroma']"
    check("offered", told.get("offer") == "True ['Razer Goliathus Extended Chroma']" and told["cancel"].startswith("True Cancelled"), f"{told.get('offer')}, {told.get('cancel') or told}")
    check("offered", told.get("done") == f"True {both} Done", told.get("done"))
    check("offered", told.get("lists") == "['From lists, not from the device']", f"the number of the model: {told.get('lists')}")
    check("offered", told.get("search") == "None (False, 'V4 Lighting has no driver for it yet.') New: SteelSeries Rival None", told.get("search"))
    told = said(GARBAGE)
    check("garbage", told.get("garbage") == "True True", told)


def told():
    text = py("from v4.system import setup; print(setup.JOBS['mouse'][1])")
    limits = [str(int(number)) for number in re.search(r"PER_MINUTE = (\d+), PER_DAY = (\d+)", (APP / "v4/native/mouse_light.c").read_text()).groups()]
    check("told", "no other program" not in text and all(word in text for word in ("very program", "wear", "compiler", *limits)), text)


BEFORE = {path.name for path in APP.iterdir()}
PARTS = (headers, damaged, useless, compiler, packages, qt, folder, quit, updated, menu, saved, key, length, words,
         swapped, rules, renewed, faster, bus, removed, uninstall, relative, gone, former, ended, found, jobs, offered, told)
for part in PARTS:
    if not sys.argv[1:] or part.__name__ in sys.argv[1:]:
        try:
            part()
        except Exception as error:
            check(part.__name__, False, f"the check itself ended: {error!r}")
check("traces", {path.name for path in APP.iterdir()} == BEFORE, "the folder of the app itself has nothing new in it")
print(f"{run_count - len(bad)} of {run_count} passed" + (f". Failed: {', '.join(dict.fromkeys(bad))}" if bad else ""))
sys.exit(bool(bad))
