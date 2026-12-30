"""How the window, the lighting service and the command line find and talk to each other."""
import hashlib
import json
import logging
import mmap
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, suppress
from pathlib import Path

from . import secrets
from .layout import KEYS
from .settings import FOLDER, data, write

WINDOWS = sys.platform == "win32"
INSTANCE = os.environ.get("V4_INSTANCE", "")  # checks set it, so they never meet the running app: its locks, memory and notes are its own


def _runtime():
    """The folder for notes between the processes. Without one from the system, each user gets their own in /tmp."""
    folder = os.environ.get("XDG_RUNTIME_DIR")
    name = "v4-lighting" + (f"-{INSTANCE}" if INSTANCE else "")
    if folder or WINDOWS:
        return Path(folder or tempfile.gettempdir()) / name
    return Path(tempfile.gettempdir()) / f"{name}-{os.getuid()}"


RUNTIME = _runtime()
NAMES = "Local\\V4Lighting" + (f"-{INSTANCE}-" if INSTANCE else "")  # of locks and shared memory on Windows: per signed-in session
DENIED, EXISTS = 5, 183  # Windows error numbers


def private(folder=None):
    """Make the folder for the notes and see that nobody else can write into it: in /tmp another user could have made it first."""
    folder = folder or RUNTIME
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not WINDOWS:
        state = folder.stat()
        if state.st_uid != os.getuid():
            raise PermissionError(f"{folder} belongs to another user. Remove it, or set XDG_RUNTIME_DIR to a folder of yours.")
        if state.st_mode & 0o022:
            folder.chmod(0o700)
    return folder
SIZE = 1 << 20  # of which only the used part takes memory: lights in the thousands still fit
VERSION = 8  # of the shared frame; raise it when its fields change
RELEASE = 3  # raise it with every version that is handed out: a copy takes the lights over from another only if it is newer


def single_instance(name, folder=None):
    """Return a lock to keep for the life of the process, or None if another one holds it. Without `folder` its file is in the runtime folder,
    which may be emptied or be another one for the next process."""
    if WINDOWS:
        import ctypes
        import ctypes.wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = ctypes.wintypes.HANDLE
        handle = kernel.CreateMutexW(None, False, NAMES + name)
        if not handle and ctypes.get_last_error() == DENIED:
            logging.warning("%s is locked by a V4 Lighting that was started with other rights, such as 'as administrator'", name)
        if handle and ctypes.get_last_error() == EXISTS:  # it exists. An open handle here would keep it so forever
            kernel.CloseHandle(ctypes.c_void_p(handle))
            return None
        return handle or None
    import fcntl
    folder = folder or private()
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


def send(name, why=""):
    """`why`: for the log of the other process, if it collects the note instead of only receiving it."""
    if why:
        leave(name, why)
    else:
        (private() / name).touch()


def receive(name):
    """True once for each time another process called send(name)."""
    try:
        os.unlink(f"{RUNTIME}{os.sep}{name}")  # asked many times a second, and a Path takes longer to make than this
        return True
    except OSError:
        return False


def leave(name, text):
    """Like send(), with a text for collect(name) in the other process. A newer one replaces it."""
    write(private() / name, text)


def collect(name):
    """The text left by another process, once, or None."""
    note = f"{RUNTIME}{os.sep}{name}"  # as in receive()
    mine = f"{note}.{os.getpid()}.taken"
    try:
        os.replace(note, mine)  # first: one that is left from now on is the next
    except OSError:
        return None
    mine = Path(mine)
    try:
        text = mine.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        text = None
    mine.unlink(missing_ok=True)
    return text


def _shared(name, size):
    """Memory that every process of the app sees under this name. It starts as zeros."""
    if WINDOWS:
        return mmap.mmap(-1, size, tagname=NAMES + name.capitalize())
    private()
    with open(RUNTIME / name, "a+b") as file:
        file.truncate(size)
        return mmap.mmap(file.fileno(), size)


class Live:
    """The newest message from one process to another: by default the frame now on the lights, for the window.
    The end of the memory says when somebody last looked at it, so that the other side need not write what nobody looks at."""
    def __init__(self, name="live"):
        self.memory, self.raw, self.last = _shared(name, SIZE), None, None

    def publish(self, frame):
        data = json.dumps({**frame, "version": VERSION}, separators=(",", ":")).encode() + b"\0"
        self.memory[:len(data)] = data

    def watched(self):
        """Whether somebody has looked at it within the last second."""
        return 0 <= time.monotonic() - struct.unpack_from("<d", self.memory, SIZE - 8)[0] < 1

    def version(self):
        """The version of whoever wrote the latest frame, also if this copy can't read it. None without one."""
        try:
            return int(json.loads(self.memory[:max(0, self.memory.find(b"\0", 0))])["version"])
        except (ValueError, KeyError, TypeError, RecursionError):
            return None

    def read(self, watching=False):
        """The latest frame, or None if there is none, it is damaged, or another version wrote it. `watching`: somebody looks at it, so
        one a second is not enough. Only then is anything written into the memory."""
        if watching:
            struct.pack_into("<d", self.memory, SIZE - 8, time.monotonic())
        for _ in range(5):  # one that is just being written can't be read, and is whole some microseconds later
            raw = self.memory[:max(0, self.memory.find(b"\0", 0))]
            if raw == self.raw:  # some messages stay for hours and are long
                break
            self.raw, self.last = raw, None
            with suppress(ValueError, RecursionError):
                frame = json.loads(raw)
                self.last = frame if isinstance(frame, dict) and frame.get("version") == VERSION else None
                break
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


DOOR = "interface.sock"  # in RUNTIME, and on Windows
KEY = "interface.json"   # in secrets.folder(): {"port", "token"}. See service/programs.py


def tell(message, seconds=3):
    """Send one message to the interface for programs, as such a program would, and return the answer. Raises OSError if it is not there."""
    if WINDOWS:
        said = secrets.read(KEY)
        link, first = socket.create_connection(("127.0.0.1", int(said.get("port", 0))), seconds), [{"token": said.get("token")}]
    else:
        link, first = socket.socket(socket.AF_UNIX), []
    with link:
        link.settimeout(seconds)
        if not WINDOWS:
            link.connect(str(RUNTIME / DOOR))
        with link.makefile("rwb") as file:
            for one in (*first, message):
                file.write(json.dumps(one).encode() + b"\n")
                file.flush()
                answer = file.readline()
        if not answer:
            raise ConnectionError("it hung up")
        return json.loads(answer)


def elevated():
    """Whether this process was started "as administrator" on Windows, by a user who normally isn't. It would lock the others out of
    the app's shared memory, and needs no such rights for anything."""
    if not WINDOWS:
        return False
    import ctypes
    from ctypes import wintypes
    advapi, kernel = ctypes.WinDLL("advapi32"), ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    advapi.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    token, kind, size = wintypes.HANDLE(), wintypes.DWORD(), wintypes.DWORD()
    if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)):  # 8: TOKEN_QUERY
        return False
    try:
        # 18: TokenElevationType. 2: the full half of a split token. 1: no split at all, as with the built-in administrator
        return bool(advapi.GetTokenInformation(token, 18, ctypes.byref(kind), 4, ctypes.byref(size))) and kind.value == 2
    finally:
        kernel.CloseHandle(token)


def code():
    """Names this copy of the app and what its files are now, so that a service can say which of them it runs."""
    parts = [str(FOLDER).encode()]
    for path in sorted(path for path in (FOLDER / "v4").rglob("*") if "__pycache__" not in path.parts and path.is_file()):
        parts += [str(path.relative_to(FOLDER)).encode(), hashlib.sha256(path.read_bytes()).digest()]
    return hashlib.sha256(b"\0".join(parts)).hexdigest()[:16]


FROZEN = getattr(sys, "frozen", False)  # the ready-built program, which is its own Python
CONSOLE = "v4lighting-cli.exe"  # of the two programs of a ready-built one, that with input and output, see packaging/windows
WINDOWED = "V4Lighting.exe"     # and that without a console window


def command(*arguments):
    """Start this app. Give it no window by the creation flags: it must keep what it writes."""
    if FROZEN:
        return [str(Path(sys.executable).with_name(CONSOLE)), *arguments]
    return [sys.executable, str(FOLDER / "v4lighting.py"), *arguments]


def helper(module):
    """Start one of the app's own modules as a process of its own."""
    return command("--helper", module) if FROZEN else [sys.executable, "-m", module]


def program():
    """What a command that starts this copy of the app names: tells its sign-in entry from that of another copy."""
    return Path(sys.executable).with_name(WINDOWED) if FROZEN else FOLDER / "v4lighting.py"


def start_service():
    """Start the lighting service. If one of this version is already running, the new one exits by itself. One of another version ends first.
    What it says before its log is open, such as a failed import, goes to service-errors.log."""
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}
    errors = subprocess.DEVNULL
    with suppress(OSError):
        folder = data()
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = folder / "service-errors.log"
        errors = open(path, "w" if path.exists() and path.stat().st_size > 200000 else "a", encoding="utf-8")
    try:
        return subprocess.Popen(command("--service"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=errors, **options)
    finally:
        if errors != subprocess.DEVNULL:
            errors.close()


def last_error():
    """The last line of what a service wrote that failed, or "". For the user when the lights don't start."""
    for name in ("service-errors.log", "status.log"):
        with suppress(OSError, UnicodeDecodeError):
            lines = [line.strip() for line in (data() / name).read_text(encoding="utf-8").splitlines() if "Error" in line or "error" in line or " is missing " in line]
            if lines:
                return lines[-1][-200:]
    return ""
