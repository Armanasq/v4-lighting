"""Qt for Python (PySide6), which draws the window.

The distribution's own package is preferred, see setup-root.sh. Where there is none, the app gets a private copy:
the two official packages from PyPI, pinned by hash and unpacked into a folder of the app. They are plain
archives, so this needs no pip, no python3-venv and no password, and the system's Python is never changed.
"""
import ctypes
import errno
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from .fetch import FetchError as QtError, fetch

# To update: take the new addresses, hashes and sizes from https://pypi.org/pypi/PySide6-Essentials/json and
# https://pypi.org/pypi/shiboken6/json, and the limits from requires_python and the manylinux number in the names.
VERSION = "6.12.1"
PYTHON = (3, 10), (3, 16)  # from, and before
OLDEST = 6, 9  # Qt that can draw the window: RectangularShadow in window/qml is that new. setup-root.sh asks for it too
QML = "Controls/Basic", "Dialogs", "Effects", "Shapes", "Templates"  # what the window takes from QtQuick. Some systems package each on its own
SOURCE = "https://files.pythonhosted.org/packages/"
PACKAGES = {  # machine: (oldest glibc, ((address, SHA-256, bytes), ...))
    "x86_64": ((2, 34), (
        ("84/58/7ecca315073e1ef37bacc1d5afcf005cb91a9ca1c98224d17cfd7bb252f4/pyside6_essentials-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl",
         "a00502f8690532b30eb5a40fc2b9268cb43448c668030812f29b542c09f5cec2", 84588205),
        ("09/5d/9312919bf4b9697d55eab81345e7e549e0d45f0414452ef7624782f5721e/shiboken6-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl",
         "d03e14ac31e1c14929ac3962120000165a14d87ffef518c6b06457786c1b6f03", 296599))),
    "aarch64": ((2, 39), (
        ("39/0d/1c7559f3bd46a3b2edbf721e55a0bf573a0b6d2e1a111ff6f82594f8ac31/pyside6_essentials-6.12.1-cp310-abi3-manylinux_2_39_aarch64.whl",
         "4974e608791e40f5280a5f6f001151705be0a3f5624c789b953a54ca56939b55", 83999011),
        ("bf/0f/bc297bc07a0bd424ea5e098c348536b8c9b40dba7afc3edca3780840894a/shiboken6-6.12.1-cp310-abi3-manylinux_2_39_aarch64.whl",
         "dfaa78c84515c0ca6c960092e0482e92792073020afaa986e6ac5d4e35fb4cab", 293860))),
}
UNPACKED = 260_000_000  # bytes, a little more than the real size
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "v4-lighting"
FOLDER = DATA / f"qt-{VERSION}"  # it gets this name only when it is complete
BUNDLED = Path(__file__).resolve().parents[2] / "qt"  # a Linux package brings its own here, see packaging/linux
# What the private copy takes from the system. setup-root.sh installs them.
LIBRARIES = ("libEGL.so.1", "libGL.so.1", "libX11-xcb.so.1", "libdbus-1.so.3", "libfontconfig.so.1", "libfreetype.so.6",
             "libglib-2.0.so.0", "libgthread-2.0.so.0", "libgssapi_krb5.so.2", "libwayland-client.so.0", "libwayland-cursor.so.0",
             "libxcb-cursor.so.0", "libxcb-icccm.so.4", "libxcb-image.so.0", "libxcb-keysyms.so.1", "libxcb-randr.so.0",
             "libxcb-render-util.so.0", "libxcb-shape.so.0", "libxcb-shm.so.0", "libxcb-sync.so.1", "libxcb-xfixes.so.0",
             "libxcb-xkb.so.1", "libxkbcommon.so.0", "libxkbcommon-x11.so.0")


def load():
    """Make PySide6 importable in this process, or raise ModuleNotFoundError with the name PySide6.

    The window must call this before it uses Qt: without the X11 libraries Qt would end the program with no message."""
    own = BUNDLED if BUNDLED.is_dir() else FOLDER
    if own.is_dir() and str(own) not in sys.path:
        sys.path.insert(0, str(own))  # first: it is only there if the PySide6 that this Python has could not be used
    try:
        from PySide6 import QtCore
        if QtCore.__version_info__[:2] < OLDEST:
            raise ImportError(f"version {QtCore.__version__} is too old")
        import PySide6.QtQuick, PySide6.QtSvg, PySide6.QtWidgets  # noqa: F401
        parts = Path(QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.QmlImportsPath)) / "QtQuick"
        lacking = [part for part in QML if not (parts / part / "qmldir").exists()]
        if lacking:
            raise ImportError(f"QtQuick lacks {', '.join(lacking)}")
        plugins = Path(QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.PluginsPath))
        ctypes.CDLL(str(plugins / "platforms/libqxcb.so"))
    except (ImportError, OSError) as error:
        raise ModuleNotFoundError(f"Qt can't be used: {error}", name="PySide6") from error


def problem():
    """Why Qt can't be used, or "". Tried in another process, so a half working Qt never stays in this one."""
    code = "import sys; sys.path.insert(0, sys.argv[1]); from v4.system.qt import load; load()"
    result = subprocess.run([sys.executable, "-B", "-c", code, str(Path(__file__).resolve().parents[2])], capture_output=True, text=True, errors="replace")
    lines = result.stderr.strip().splitlines()
    return (lines[-1].split(": ", 1)[-1] if lines else f"it ended with code {result.returncode}") if result.returncode else ""


def missing_libraries():
    missing = []
    for name in LIBRARIES:
        try:
            ctypes.CDLL(name)
        except OSError:
            missing.append(name)
    return missing


def refusal():
    """Why the private copy can't work on this computer, or ""."""
    machine, (oldest, newest) = platform.machine(), PYTHON
    if machine not in PACKAGES:
        return f"There is no ready-made Qt for this kind of processor ({machine})."
    if not oldest <= sys.version_info[:2] < newest:
        return f"The ready-made Qt does not work with Python {platform.python_version()}."
    kind, version = platform.libc_ver()
    needed = PACKAGES[machine][0]
    if kind != "glibc" or tuple(map(int, version.split(".")[:2])) < needed:
        return f"This system is too old for the ready-made Qt, which needs glibc {needed[0]}.{needed[1]}."
    return ""


def download(report=lambda percent: None):
    """Get the private copy. report(percent) may raise QtError to stop; the next call goes on from there."""
    import fcntl
    reason = refusal()
    if reason:
        raise QtError(reason)
    files = PACKAGES[platform.machine()][1]
    parts = [DATA / (Path(address).name + ".part") for address, *_ in files]
    total = sum(size for *_, size in files)
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with open(DATA / "qt.lock", "w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise QtError("Another window of V4 Lighting is downloading Qt already. Try again when it is finished.") from None
            if FOLDER.is_dir():
                return
            there = sum(part.stat().st_size for part in parts if part.exists())
            needed, free = total - there + UNPACKED, shutil.disk_usage(DATA).free
            if free < needed:
                raise QtError(f"The disk is too full: Qt needs {needed // 10**6} MB in {DATA}, and {free // 10**6} MB are free.")
            finished = 0
            for (address, digest, size), part in zip(files, parts):
                fetch("Qt", SOURCE + address, digest, size, part, lambda have: report((finished + have) * 95 // total))
                finished += size
            new = DATA / "qt.new"
            shutil.rmtree(new, ignore_errors=True)
            for part in parts:
                with zipfile.ZipFile(part) as archive:
                    archive.extractall(new)
            os.sync()  # else a power failure soon after this leaves files without content under the name of a complete folder
            new.rename(FOLDER)
            for old in [*parts, *DATA.glob("*.whl.part"), *DATA.glob("qt-*")]:
                if old != FOLDER:
                    shutil.rmtree(old) if old.is_dir() else old.unlink(missing_ok=True)
            report(100)
    except OSError as error:
        full = error.errno in (errno.ENOSPC, errno.EDQUOT)
        raise QtError("The disk is full. Free some space and try again." if full else
                      f"Qt can't be saved in {DATA}: {error.strerror or error}") from error


def remove():
    """Delete the private copy and anything left of a download."""
    for path in [*DATA.glob("qt-*"), DATA / "qt.new"]:
        shutil.rmtree(path, ignore_errors=True)
    for path in [*DATA.glob("*.whl.part"), DATA / "qt.lock"]:
        path.unlink(missing_ok=True)
    try:
        DATA.rmdir()
    except OSError:
        pass  # not there, or something else is in it
