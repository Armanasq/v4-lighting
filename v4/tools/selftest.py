"""`v4lighting.py --selftest`: is this copy of the app complete? Run on every built package before it is handed out.

It imports every module, loads the ready-built libraries, reads the product lists and compiles every page of the window. Of a Linux package
it also sees that the drivers came built, and of an installed one that its rule and its programs are there. It starts no service, opens no
device and writes only into a temporary folder.
"""
import ctypes
import importlib
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

# Only for the other system, so they can't be imported here.
ELSEWHERE = {"win32": {"v4.devices.controls", "v4.devices.backends.openrazer", "v4.devices.backends.razer", "v4.devices.backends.serial"},
             "linux": set()}
WINDOWS_ONLY = {"v4.devices.backends.lamparray_windows", "v4.devices.network.bluetooth_windows", "v4.service.power_windows",
                "v4.service.tray_windows", "v4.system.windows_hid"}
INSTALLED = Path("/usr/lib/v4-lighting")  # where the Linux package puts the app, see packaging/linux
LIBRARIES = "libX11.so.6", "libXi.so.6", "libgio-2.0.so.0"  # loaded by Linux only when keys, Bluetooth, sleep or the tray icon are used


def _modules():
    root = Path(__file__).resolve().parents[1]  # the sources, which a ready-built program also carries. Not pkgutil: it takes data folders for packages
    names = sorted(".".join(("v4", *path.relative_to(root).with_suffix("").parts)).removesuffix(".__init__") for path in root.rglob("*.py")
                   if path.name != "__main__.py")
    skip = ELSEWHERE.get(sys.platform, set()) | (WINDOWS_ONLY if sys.platform != "win32" else set())
    failed = []
    for name in names:
        if name in skip:
            continue
        try:
            importlib.import_module(name)
        except Exception as error:
            failed.append(f"{name}: {type(error).__name__}: {error}")
    if len(names) < 100:  # a freezer that left modules out leaves them out of this list too
        failed.append(f"only {len(names)} modules were found")
    return failed, f"{len(names) - len(skip & set(names))} modules"


def _qt():
    """On Linux Qt is the system's or a copy of the app's own, which load() finds. It comes first: all that follows needs it."""
    from ..system import qt
    qt.load()
    from PySide6 import QtCore
    return [], f"Qt {QtCore.__version__}"


def _parts():
    """What is imported only when it is needed, so that a freezer can't see it, and on Linux what a package has to depend on."""
    names, libraries = ["numpy"], ()
    if sys.platform == "win32":
        names += ["hid", "pyaudiowpatch", "bleak", "bleak.backends.winrt.client", "bleak.backends.winrt.scanner", "ssl"]
    else:
        names += ["PySide6.QtQuick3D", "ssl", "sqlite3"]  # the Room page is drawn by the first
        libraries = LIBRARIES
        if importlib.util.find_spec("openrazer"):  # only with OpenRazer does the app use D-Bus from Python
            names += ["dbus", "openrazer.client"]
    failed = []
    for name, load in [(name, importlib.import_module) for name in names] + [(name, ctypes.CDLL) for name in libraries]:
        try:
            load(name)
        except Exception as error:
            failed.append(f"{name}: {type(error).__name__}: {error}")
    return failed, f"{len(names) + len(libraries)} parts from others"


def _engine():
    from ..engine import native
    patterns = native.patterns()
    return ([] if patterns else ["the engine has no patterns"]), f"the engine, {len(patterns)} patterns"


def _lists():
    from ..devices.products import products
    return ([] if len(products()) > 100 else ["the product lists are short"]), f"{len(products())} products"


def _pages():
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    application = QGuiApplication.instance() or QGuiApplication(["selftest", "-platform", "offscreen"])
    engine, failed = QQmlEngine(), []
    pages = sorted((Path(__file__).resolve().parents[1] / "window/qml").glob("*.qml"))
    for page in pages:
        component = QQmlComponent(engine, QUrl.fromLocalFile(str(page)))
        if component.status() != QQmlComponent.Ready:
            failed.append(f"{page.name}: {component.errorString().strip()}")
    del engine, application
    return failed + ([] if pages else ["no pages"]), f"{len(pages)} pages"


def _package():
    """A Linux package brings the engine and every driver built, for these very sources: else their first use would need a compiler. Once
    installed, the rule for the devices and the two programs that run as root are there too."""
    from ..engine import music, native, room_light
    from ..system import qt, setup
    installed = Path(__file__).resolve().parents[2] == INSTALLED
    if not installed and not qt.BUNDLED.is_dir():  # a package has its own Qt
        return [], "not a package: the drivers are compiled on first use"
    builds = {name: (lambda name=name: setup.build_driver(name)) for name in setup.drivers()}
    builds |= {"engine": native.build, "music": lambda: native.build(sources=music.SOURCES), "room_light": lambda: native.build(sources=room_light.SOURCES)}
    failed = []
    for name, build in builds.items():
        try:
            if build().parent != native.PREBUILT:
                failed.append(f"{name}: not ready-built")
        except Exception as error:
            failed.append(f"{name}: {type(error).__name__}: {error}")
    if installed:
        failed += [f"missing: {path}" for path in (setup.PACKAGED_RULES, setup.PACKAGED / "mouse-light", setup.PACKAGED / "light-link", setup.PACKAGED / "key-light") if not path.exists()]
        failed += [f"{program} is of other sources" for program in (setup.MOUSE, setup.LINK, setup.KEY_LIGHT) if program.parent != setup.PACKAGED]
    return failed, f"{len(builds)} ready-built libraries" + (", the device rule and both programs" if installed else "")


def run():
    folder = tempfile.mkdtemp(prefix="v4-selftest-")
    os.environ.update(V4_INSTANCE=f"selftest-{os.getpid()}", V4_DATA=folder, V4_SHARED=folder, XDG_CACHE_HOME=folder, QT_QPA_PLATFORM="offscreen")
    from v4 import __version__
    print(f"V4 Lighting {__version__} on {sys.platform}, Python {sys.version.split()[0]}{', ready-built' if getattr(sys, 'frozen', False) else ''}")
    worked = True
    windows = sys.platform == "win32"
    for step in (*(() if windows else (_qt,)), _modules, _parts, _engine, _lists, _pages, *(() if windows else (_package,))):
        try:
            failed, found = step()
        except Exception as error:
            failed, found = [f"{type(error).__name__}: {error}"], step.__name__.strip("_")
        print(f"{'FAIL' if failed else 'ok  '}  {found}")
        for line in failed:
            print(f"        {line}")
        worked = worked and not failed
    shutil.rmtree(folder, ignore_errors=True)  # a library that is loaded stays on Windows
    return 0 if worked else 1
