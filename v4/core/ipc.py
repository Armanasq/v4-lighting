"""How the window, the lighting service and the command line find and talk to each other."""
import json
import mmap
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .settings import FOLDER

WINDOWS = sys.platform == "win32"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()) / "v4-lighting"
SIZE = 16384
VERSION = 3  # of the shared frame; raise it when its fields change


def single_instance(name):
    """Return a lock to keep for the life of the process, or None if another one holds it."""
    if WINDOWS:
        import ctypes
        import ctypes.wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = ctypes.wintypes.HANDLE
        handle = kernel.CreateMutexW(None, False, "Local\\V4Lighting" + name)
        return handle if handle and ctypes.get_last_error() != 183 else None
    import fcntl
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    lock = open(RUNTIME / (name + ".lock"), "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lock
    except BlockingIOError:
        lock.close()
        return None


def send(name):
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    (RUNTIME / name).touch()


def receive(name):
    """True once for each time another process called send(name)."""
    try:
        (RUNTIME / name).unlink()
        return True
    except OSError:
        return False


class Live:
    """The frame now on the lights, shared from the service to the window."""
    def __init__(self):
        if WINDOWS:
            self.memory = mmap.mmap(-1, SIZE, tagname="Local\\V4LightingLive")
        else:
            RUNTIME.mkdir(mode=0o700, exist_ok=True)
            with open(RUNTIME / "live", "a+b") as file:
                file.truncate(SIZE)
                self.memory = mmap.mmap(file.fileno(), SIZE)

    def publish(self, frame):
        data = json.dumps({**frame, "version": VERSION}, separators=(",", ":")).encode() + b"\0"
        self.memory[:len(data)] = data

    def read(self):
        """The latest frame, or None if there is none, it is being written, or another version wrote it."""
        try:
            frame = json.loads(self.memory[:].split(b"\0", 1)[0])
        except ValueError:
            return None
        return frame if isinstance(frame, dict) and frame.get("version") == VERSION else None


def command(*arguments):
    return [sys.executable, str(FOLDER / "v4lighting.py"), *arguments]


def start_service():
    """Start the lighting service. If one is already running, the new one exits by itself."""
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}
    return subprocess.Popen(command("--service"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, **options)
