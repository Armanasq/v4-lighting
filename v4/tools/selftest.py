"""`v4lighting.py --selftest`: is this copy of the app complete? Run on every built package before it is handed out.

It imports every module, loads the ready-built libraries, reads the product lists and compiles every page of the window. It starts no
service, opens no device and writes only into a temporary folder.
"""
import importlib
import os
import sys
import tempfile
from pathlib import Path

# Only for the other system, so they can't be imported here.
ELSEWHERE = {"win32": {"v4.devices.controls", "v4.devices.backends.openrazer", "v4.devices.backends.razer", "v4.devices.backends.serial"},
             "linux": set()}
WINDOWS_ONLY = {"v4.devices.backends.lamparray_windows", "v4.service.power_windows", "v4.system.windows_hid"}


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


def _parts():
    """What is imported only when it is needed, so that a freezer can't see it."""
    names = ["numpy"]
    if sys.platform == "win32":
        names += ["hid", "pyaudiowpatch", "bleak", "bleak.backends.winrt.client", "bleak.backends.winrt.scanner", "ssl"]
    failed = []
    for name in names:
        try:
            importlib.import_module(name)
        except Exception as error:
            failed.append(f"{name}: {type(error).__name__}: {error}")
    return failed, f"{len(names)} parts from others"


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


def run():
    folder = tempfile.mkdtemp(prefix="v4-selftest-")
    os.environ.update(V4_INSTANCE=f"selftest-{os.getpid()}", V4_DATA=folder, V4_SHARED=folder, QT_QPA_PLATFORM="offscreen")
    from v4 import __version__
    print(f"V4 Lighting {__version__} on {sys.platform}, Python {sys.version.split()[0]}{', ready-built' if getattr(sys, 'frozen', False) else ''}")
    worked = True
    for step in (_modules, _parts, _engine, _lists, _pages):
        try:
            failed, found = step()
        except Exception as error:
            failed, found = [f"{type(error).__name__}: {error}"], step.__name__.strip("_")
        print(f"{'FAIL' if failed else 'ok  '}  {found}")
        for line in failed:
            print(f"        {line}")
        worked = worked and not failed
    return 0 if worked else 1
