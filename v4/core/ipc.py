"""How the window, the lighting service and the command line find and talk to each other."""
import hashlib
import json
import mmap
import os
import struct
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, suppress
from pathlib import Path

from .layout import KEYS
from .settings import FOLDER, write

WINDOWS = sys.platform == "win32"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()) / "v4-lighting"
SIZE = 1 << 20  # of which only the used part takes memory: lights in the thousands still fit
VERSION = 7  # of the shared frame; raise it when its fields change


def single_instance(name, folder=None):
    """Return a lock to keep for the life of the process, or None if another one holds it. Without `folder` its file is in the runtime folder,
    which may be emptied or be another one for the next process."""
    if WINDOWS:
        import ctypes
        import ctypes.wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = ctypes.wintypes.HANDLE
        handle = kernel.CreateMutexW(None, False, "Local\\V4Lighting" + name)
        if handle and ctypes.get_last_error() == 183:  # it exists. An open handle here would keep it so forever
            kernel.CloseHandle(ctypes.c_void_p(handle))
            return None
        return handle or None
    import fcntl
    folder = folder or RUNTIME
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = open(folder / (name + ".lock"), "a", encoding="utf-8")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lock
    except BlockingIOError:
        lock.close()
        return None


@contextmanager
def held(name, seconds=5, folder=None):
    """Hold a lock that other processes and threads use briefly too. Raises TimeoutError if it stays taken."""
    end = time.monotonic() + seconds
    while not (lock := single_instance(name, folder)):
        if time.monotonic() > end:
            raise TimeoutError(f"Another V4 Lighting process has kept {name} locked for {seconds} s")
        time.sleep(.001)
    try:
        yield
    finally:
        if WINDOWS:
            import ctypes
            ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(lock))
        else:
            lock.close()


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


def leave(name, text):
    """Like send(), with a text for collect(name) in the other process. A newer one replaces it."""
    RUNTIME.mkdir(mode=0o700, exist_ok=True)
    write(RUNTIME / name, text)


def collect(name):
    """The text left by another process, once, or None."""
    mine = RUNTIME / f"{name}.{os.getpid()}.taken"
    try:
        (RUNTIME / name).replace(mine)  # first: one that is left from now on is the next
        text = mine.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        text = None
    mine.unlink(missing_ok=True)
    return text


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
        self.memory, self.raw, self.last = _shared(name, SIZE), None, None

    def publish(self, frame):
        data = json.dumps({**frame, "version": VERSION}, separators=(",", ":")).encode() + b"\0"
        self.memory[:len(data)] = data

    def read(self):
        """The latest frame, or None if there is none, it is being written, or another version wrote it."""
        raw = self.memory[:max(0, self.memory.find(b"\0", 0))]
        if raw != self.raw:  # some messages stay for hours and are long
            self.raw, self.last = raw, None
            with suppress(ValueError, RecursionError):
                frame = json.loads(raw)
                self.last = frame if isinstance(frame, dict) and frame.get("version") == VERSION else None
        return self.last


class Presses:
    """Presses made on screen, from the one window to the one service, in order and without waiting: keys as
    (row, column) and free places as millimetres from the middle of the desk, those in the air with their height.

    A ring in shared memory: the header counts every press ever sent and each slot repeats its own number. A
    service that falls ROOM presses behind loses the oldest. Anything that is not a numbered, valid press is skipped."""
    ROOM = 16384
    SLOT = struct.Struct("<IHhhh")  # number, 1 for a point on the desk and 2 for one anywhere in the room, its coordinates
    PLACES = {key[1:3] for key in KEYS}
    DESK, AWAY = 3000, 20000  # millimetres from the middle of the desk

    def __init__(self):
        self.memory = _shared("presses", 8 + self.SLOT.size * self.ROOM)
        self.count = self._total() or 0  # presses from before are not repeated

    def _total(self):
        total, check = struct.unpack_from("<II", self.memory)
        return total if total ^ check == 0xFFFFFFFF else None  # None if empty, damaged or half written

    def _slot(self, number):
        return 8 + number % self.ROOM * self.SLOT.size

    def _valid(self, kind, place):
        return place in self.PLACES if kind == 0 else kind in (1, 2) and max(map(abs, place)) <= (self.AWAY if kind == 2 else self.DESK)

    def send(self, place, on_desk=False):
        """A key, or with `on_desk` a place: (x, y) on the desk or (x, y, z) anywhere."""
        kind, place = (len(place) - 1 if on_desk else 0), tuple(map(round, place))
        if not self._valid(kind, place):
            return
        self.SLOT.pack_into(self.memory, self._slot(self.count), self.count, kind, *(*place, 0)[:3])
        self.count += 1
        struct.pack_into("<II", self.memory, 0, self.count, self.count ^ 0xFFFFFFFF)

    def take(self):
        """Everything pressed since the last call: a list of keys and a list of places."""
        total, taken = self._total(), ([], [])
        if total is None:
            return taken
        first = self.count if self.count <= total else 0  # lower: the window had to start counting again
        for number in range(max(first, total - self.ROOM), total):
            found, kind, *place = self.SLOT.unpack_from(self.memory, self._slot(number))
            place = tuple(place[:3 if kind == 2 else 2])
            if found == number and self._valid(kind, place):
                taken[min(kind, 1)].append(place)
        self.count = total
        return taken


def code():
    """Names this copy of the app and what its files are now, so that a service can say which of them it runs."""
    parts = [str(FOLDER).encode()]
    for path in sorted(path for path in (FOLDER / "v4").rglob("*") if "__pycache__" not in path.parts and path.is_file()):
        parts += [str(path.relative_to(FOLDER)).encode(), hashlib.sha256(path.read_bytes()).digest()]
    return hashlib.sha256(b"\0".join(parts)).hexdigest()[:16]


def command(*arguments):
    return [sys.executable, str(FOLDER / "v4lighting.py"), *arguments]


def start_service():
    """Start the lighting service. If one of this version is already running, the new one exits by itself. One of another version ends first."""
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}
    return subprocess.Popen(command("--service"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, **options)
