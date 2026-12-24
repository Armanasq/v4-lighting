"""Qt for Python (PySide6), which draws the window.

The distribution's own package is preferred, see setup-root.sh. Where there is none, the app gets a private copy:
the two official packages from PyPI, pinned by hash and unpacked into a folder of the app. They are plain
archives, so this needs no pip, no python3-venv and no password, and the system's Python is never changed.
"""
import ctypes
import errno
import hashlib
import http.client
import os
import platform
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

# To update: take the new addresses, hashes and sizes from https://pypi.org/pypi/PySide6-Essentials/json and
# https://pypi.org/pypi/shiboken6/json, and the limits from requires_python and the manylinux number in the names.
VERSION = "6.12.1"
PYTHON = (3, 10), (3, 16)  # from, and before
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
# What the private copy takes from the system. setup-root.sh installs them.
LIBRARIES = ("libEGL.so.1", "libGL.so.1", "libX11-xcb.so.1", "libdbus-1.so.3", "libfontconfig.so.1", "libfreetype.so.6",
             "libglib-2.0.so.0", "libgthread-2.0.so.0", "libwayland-client.so.0", "libwayland-cursor.so.0",
             "libxcb-cursor.so.0", "libxcb-icccm.so.4", "libxcb-image.so.0", "libxcb-keysyms.so.1", "libxcb-randr.so.0",
             "libxcb-render-util.so.0", "libxcb-shape.so.0", "libxcb-shm.so.0", "libxcb-sync.so.1", "libxcb-xfixes.so.0",
             "libxcb-xkb.so.1", "libxkbcommon.so.0", "libxkbcommon-x11.so.0")
TRIES = 5


class QtError(Exception):
    pass


def load():
    """Make PySide6 importable in this process, or raise ModuleNotFoundError with the name PySide6.

    The window must call this before it uses Qt: without the X11 libraries Qt would end the program with no message."""
    if FOLDER.is_dir() and str(FOLDER) not in sys.path:
        sys.path.append(str(FOLDER))  # last, so a PySide6 that this Python already has is used first
    try:
        from PySide6 import QtCore
        import PySide6.QtWidgets
        plugins = Path(QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.PluginsPath))
        ctypes.CDLL(str(plugins / "platforms/libqxcb.so"))
    except (ImportError, OSError) as error:
        raise ModuleNotFoundError(f"Qt can't be used: {error}", name="PySide6") from error


def problem():
    """Why Qt can't be used, or "". Tried in another process, so a half working Qt never stays in this one."""
    code = "import runpy, sys; runpy.run_path(sys.argv[1])['load']()"
    result = subprocess.run([sys.executable, "-B", "-c", code, __file__], capture_output=True, text=True, errors="replace")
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


def _fetch(address, digest, size, part, progress):
    """Download one file, going on where an earlier try stopped."""
    failures, have = 0, part.stat().st_size if part.exists() else 0
    while have < size:
        before, reason = have, "The connection was closed"
        request = urllib.request.Request(SOURCE + address, headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                if answer.status != 206:
                    have = 0  # it starts from the beginning
                with open(part, "ab" if have else "wb") as file:
                    while have < size and (data := answer.read(1 << 16)):
                        file.write(data)
                        have += len(data)
                        progress(have)
        except urllib.error.HTTPError as error:
            raise QtError(f"The server that has Qt answered: {error.code} {error.reason}. Try again later.") from error
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError, ssl.SSLError) as error:
            reason = getattr(error, "reason", None) or error
            if isinstance(reason, ssl.SSLCertVerificationError):
                raise QtError("The server that has Qt could not prove who it is. Check the date of this computer and "
                              f"that the package ca-certificates is installed. ({reason.verify_message})") from error
        failures = 0 if have > before else failures + 1
        if failures == TRIES:
            raise QtError("Qt could not be downloaded. Check the internet connection and try again; it goes on where "
                          f"it stopped. ({reason})")
        if have < size:
            time.sleep(1)
    with open(part, "rb") as file:
        found = hashlib.sha256()
        while data := file.read(1 << 20):
            found.update(data)
    if found.hexdigest() != digest:
        part.unlink()
        raise QtError("The download of Qt was damaged and is deleted. Try again.")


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
                _fetch(address, digest, size, part, lambda have: report((finished + have) * 95 // total))
                finished += size
            new = DATA / "qt.new"
            shutil.rmtree(new, ignore_errors=True)
            for part in parts:
                with zipfile.ZipFile(part) as archive:
                    archive.extractall(new)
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
