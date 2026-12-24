"""How the window, the lighting service and the command line find and talk to each other."""
import json
import mmap
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from .layout import KEYS
from .settings import FOLDER

WINDOWS = sys.platform == "win32"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()) / "v4-lighting"
SIZE = 16384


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


def _shared(name, size):
    """Memory that every process of the app sees under this name. It starts as zeros."""
    if WINDOWS:
        return mmap.mmap(-1, size, tagname="Local\\V4Lighting" + name.capitalize())
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    with open(RUNTIME / name, "a+b") as file:
        file.truncate(size)
        return mmap.mmap(file.fileno(), size)


class Live:
    """The newest message from one process to another: by default the frame now on the lights, for the window."""
    def __init__(self, name="live"):
        self.memory = _shared(name, SIZE)

    def publish(self, frame):
        data = json.dumps(frame, separators=(",", ":")).encode() + b"\0"
        self.memory[:len(data)] = data

    def read(self):
        """The latest frame, or None if there is none or it is being written right now."""
        try:
            return json.loads(self.memory[:].split(b"\0", 1)[0])
        except (ValueError, RecursionError):
            return None


class Presses:
    """Keys pressed on screen, from the one window to the one service, in order and without waiting.

    A ring in shared memory: the header counts every press ever sent and each slot repeats its own number. A
    service that falls ROOM presses behind loses the oldest. Anything that is not a numbered key is skipped."""
    ROOM = 16384
    PLACES = {key[1:3] for key in KEYS}

    def __init__(self):
        self.memory = _shared("presses", 8 + 8 * self.ROOM)
        self.count = self._total() or 0  # presses from before are not repeated

    def _total(self):
        total, check = struct.unpack_from("<II", self.memory)
        return total if total ^ check == 0xFFFFFFFF else None  # None if empty, damaged or half written

    def send(self, place):
        struct.pack_into("<IBB", self.memory, 8 + self.count % self.ROOM * 8, self.count, *place)
        self.count += 1
        struct.pack_into("<II", self.memory, 0, self.count, self.count ^ 0xFFFFFFFF)

    def take(self):
        """The LED positions pressed since the last call."""
        total, places = self._total(), []
        if total is None:
            return places
        first = self.count if self.count <= total else 0  # lower: the window had to start counting again
        for number in range(max(first, total - self.ROOM), total):
            found, *place = struct.unpack_from("<IBB", self.memory, 8 + number % self.ROOM * 8)
            if found == number and tuple(place) in self.PLACES:
                places.append(tuple(place))
        self.count = total
        return places


def command(*arguments):
    return [sys.executable, str(FOLDER / "v4lighting.py"), *arguments]


def start_service():
    """Start the lighting service. If one is already running, the new one exits by itself."""
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}
    return subprocess.Popen(command("--service"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, **options)
