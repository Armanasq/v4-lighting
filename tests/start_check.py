#!/usr/bin/env python3
"""Check of the way from a fresh download to working lights, and of keeping it. Nothing is installed or loaded from the internet. About 2 minutes.

    python3 tests/start_check.py [part ...]

It runs in namespaces of its own: no network, no devices, no session, a home folder of its own. It needs gcc. Without PySide6 (V4_QT names
its folder) the part "qt" is skipped. V4_APP names another copy of the app to check instead of this one.

Pass criteria, written before the first run:
  headers   for every file in v4/native: a change of any file that gcc -MM names for it changes the name of what is compiled. That holds for
            the engine, the room and the mouse helper too, whose files are listed by hand
  damaged   a compiled driver, engine and SMBus guard that a power failure emptied is compiled again, and then loads
  useless   a compiler that makes useless files is started once for a driver, not each time that it is asked for
  compiler  is missing if there is none, whatever was compiled before
  packages  Debian's PySide6 is used from 6.9 on, with all parts that the window imports. With none or 6.8.2 the system gets only libraries.
            Arch's comes with QtSvg. A cc without the headers of C is not enough for the mouse helper
  qt        PySide6 without QtQuick, without one of the parts of QtQuick, or 6.8 counts as missing. The app's own copy goes before it
  question  a part that is there but can't be used is asked for once. Then the app ends with code 1 and says so
  fetch     of two downloads of OpenRGB at once one works, the other says why not
  folder    from a folder that can't be written, --select ends with one line, and the service runs
  quit      --quit also ends a service that is still building the engine
  menu      GLib reads the exact path back from the menu entry, with spaces, umlauts, %, $, quotes, ` and \\ in it. It is installed without GNOME too
  saved     3 processes that add 40 lights each at the same moment: 120 are there
  key       a new key of a bridge ends the running connection
  length    a light whose length the user changes every 2 s for 16 s is never away for more than 4 s
  traces    this check leaves nothing in the app's folder, where the next one would take it for the user's settings
  words     a full disk and a silent Bluetooth lamp are named as what they are
"""
import json
import os
import re
import shutil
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
                                 'mount -t tmpfs none /run; mount -t tmpfs none /sys; ip link set lo up; exec "$@"', "sh", sys.executable, __file__, *sys.argv[1:]],
                                env=env).returncode)
    finally:
        shutil.rmtree(folder, ignore_errors=True)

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
    found = json.loads(py("""import json; from v4.engine import native, room_light; from v4.system import setup
print(json.dumps({"engine.c": [p.name for p in native.SOURCES], "room_light.c": [p.name for p in room_light.SOURCES]}))"""))
    found["mouse_light.c"] = re.findall(r"[\w.]+\.[ch]", re.search(r'for name in \(("holtek[^)]*)\)', (APP / "v4/system/setup.py").read_text())[1])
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
                       ("engine", "from v4.engine import native; path = native.build()"),
                       ("guard", "from v4.system.setup import build_driver; path = build_driver('no_smbus')")):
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


def fetch():
    program = b"#!/bin/sh\nmkdir squashfs-root && echo >squashfs-root/AppRun\nexit\n" + b"#" * 400_000
    (TMP / "program").write_bytes(program)
    server = subprocess.Popen([sys.executable, "-c", """import http.server, sys, time
class Slow(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        data, start = open(sys.argv[1], "rb").read(), int(self.headers.get("Range", "bytes=0-")[6:-1])
        self.send_response(206 if start else 200); self.send_header("Content-Length", len(data) - start); self.end_headers()
        for i in range(start, len(data), 20000): self.wfile.write(data[i:i + 20000]); time.sleep(.1)
    log_message = lambda *_: None
http.server.ThreadingHTTPServer(("127.0.0.1", 8099), Slow).serve_forever()""", str(TMP / "program")])
    import hashlib
    time.sleep(1)
    env = home()
    code = f"""from v4.system import openrgb
openrgb.SOURCE, openrgb.UNPACKED, openrgb.copy = "http://127.0.0.1:8099/", 1, lambda: ((0, 0), "t", "x", {hashlib.sha256(program).hexdigest()!r}, {len(program)})
try: openrgb.download(); print("there" if openrgb.program() else "gone")
except Exception as error: print(type(error).__name__, error)"""
    both = [subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(APP)!r})\n{code}"], env=env, stdout=subprocess.PIPE, text=True) for _ in range(2)]
    said = sorted(process.communicate(timeout=120)[0].strip() for process in both)
    server.kill()
    check("fetch", said[1:] == ["there"] and "is downloading OpenRGB already" in said[0], str(said))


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
    lines = result.stderr.strip().splitlines()
    check("folder", result.returncode == 1 and len(lines) == 1 and "can't write there" in lines[0], f"--select: {len(lines)} lines, the last: {lines[-1:]}")
    subprocess.run(["umount", app], check=True)
    subprocess.run([sys.executable, app / "v4lighting.py", "--quit"], env=env)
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


BEFORE = {path.name for path in APP.iterdir()}
PARTS = headers, damaged, useless, compiler, packages, qt, fetch, folder, quit, menu, saved, key, length, words
for part in PARTS:
    if not sys.argv[1:] or part.__name__ in sys.argv[1:]:
        try:
            part()
        except Exception as error:
            check(part.__name__, False, f"the check itself ended: {error!r}")
check("traces", {path.name for path in APP.iterdir()} == BEFORE, "the folder of the app itself has nothing new in it")
print(f"{run_count - len(bad)} of {run_count} passed" + (f". Failed: {', '.join(dict.fromkeys(bad))}" if bad else ""))
sys.exit(bool(bad))
