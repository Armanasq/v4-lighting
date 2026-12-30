"""A small picture of each screen, for the effect that lets the lights go on where the screen ends.

    screen = Screen()
    screen.want(True)          reads on a thread of its own from now on, until want(False)
    screen.seen                the latest Seen, or None: nothing was read yet, or the screen is locked
    screen.trouble             why nothing can be read, for the user

One of these is in the service (Service.screen) and every effect that needs the screen takes its `seen`, so it is read once however many there are. Player.frames()
calls its `screen` for it while an engine is in Player.watching: that is so while a layer shows whose pattern has V4E_TO_SCREEN in native/engine.c.

Seen.number       counts the pictures that differ. The same number: nothing on any screen changed, and it is the same object
Seen.at           time.monotonic() just before it was read
Seen.monitors     from left to right: their place in pixels and their size in mm
Seen.pictures     for each monitor Monitor.grid = (columns, rows) pixels, at most GRID a side (240 x 135 for 16:9), row by row from the top left, 4 bytes each: blue,
                  green, red as on the screen (sRGB), and one that means nothing. engine/native.py, cells(monitor, picture), makes linear light of it: a mean for
                  each 3 x 3 pixels, 80 x 45 x (red, green, blue) as float32
Where they are in the room: Player.standing(seen.monitors, 0) gives [(core.ambient.Stand, number of the monitor), ...] in mm from the middle of the desk's top,
                  as room.lifted() has the lights; Stand.corners() has the four corners of the picture (x, y, z), and Stand.seen(points) the other way round.

It is read while such an effect shows and at no other time. A picture has at most GRID pixels a side and lives in memory until the next one; it is never
written to a file or a log and never sent anywhere. docs/dev/SCREEN.md says which ways were measured and why this one is used.

On X11 the X server itself makes the picture small, on the graphics card, and says when anything on the screen changed: until then nothing is read. This
goes through XCB, as in pointer.py: when the X server goes, Xlib would end the process, and this only gets no answer.
"""
import contextlib
import ctypes
import ctypes.util
import os
import select
import struct
import subprocess
import sys
import threading
import time
from dataclasses import dataclass

GRID = 240          # pixels on the longer side of the small picture
FASTEST = 1 / 60    # seconds between two pictures: no light takes more
ASKING = 1 / 25     # the same where the system does not say that something changed, and each time costs more
CALM = 2., .2       # there: after so many seconds without a change it looks only so often
AGAIN = 3           # seconds until the system is asked anew after it did not answer
MONITORS = 2        # seconds after which it is looked up again which monitors there are
WAYLAND = "Your desktop runs on Wayland, which does not let apps see the screen, so the lights cannot follow it. To use this, choose 'Ubuntu on Xorg' when you log in."
NEEDS = "Seeing what is on the screen needs an X11 session with the RENDER and RANDR extensions."


@dataclass(frozen=True)
class Monitor:
    x: int
    y: int
    width: int       # pixels
    height: int
    wide: float      # mm of the picture, as the monitor says, 0 if it does not
    high: float

    @property
    def grid(self):
        """Columns and rows of its small picture."""
        most = max(self.width, self.height)
        return max(1, round(self.width * GRID / most)), max(1, round(self.height * GRID / most))


@dataclass(frozen=True)
class Seen:
    monitors: tuple  # from left to right
    pictures: tuple  # for each its small picture: 4 bytes a pixel, blue, green, red and one that means nothing
    at: float        # time.monotonic() just before it was read
    number: int      # one more with each that is another one


class Screen:
    def __init__(self, reader=None):
        self.reader, self.seen, self.trouble = reader or globals()["reader"], None, ""
        self.stop, self.count = None, 0  # stop: of the thread that reads now

    def want(self, on):
        if on and not self.stop:
            self.stop = threading.Event()
            threading.Thread(target=self._run, args=(self.stop,), name="screen", daemon=True).start()
        elif not on and self.stop:
            self.stop.set()
            self.stop, self.seen, self.trouble = None, None, ""

    def close(self):
        """Nothing shows it any more."""
        self.want(False)

    def _run(self, stop):
        while not stop.is_set():
            try:
                with contextlib.closing(self.reader()) as read, _Lock() as lock:
                    self._tell(stop, None, "")
                    self._follow(stop, read, lock)
            except RuntimeError as error:
                self._tell(stop, None, str(error))
            stop.wait(AGAIN)

    def _tell(self, stop, seen, trouble):
        if self.stop is stop:  # else another thread reads by now, or none
            self.seen, self.trouble = seen, trouble

    def _follow(self, stop, read, lock):
        before = None
        while not stop.is_set():
            if lock.on:
                before = None
                self._tell(stop, None, "")
                stop.wait(.5)
                continue
            begun, found = time.monotonic(), next(read)
            if found and found[:2] != (before and before[:2]):  # a picture that is the same again is no news
                before = found
                self.count += 1
                self._tell(stop, Seen(*found, self.count), "")
            elif found is None and before:  # another desktop is in front, as the lock screen of Windows
                before = None
                self._tell(stop, None, "")
            stop.wait(max(0., begun + FASTEST - time.monotonic()))


class _Lock:
    """Whether the screen is locked. logind says so for GNOME, KDE and others: `gdbus` waits for that and costs nothing meanwhile. Where nobody says it
    the lock screen counts as any other picture."""
    def __init__(self):
        self.on, self.listener = False, None

    def __enter__(self):
        if sys.platform.startswith("linux"):
            with contextlib.suppress(OSError):
                self.listener = subprocess.Popen(["gdbus", "monitor", "--system", "--dest", "org.freedesktop.login1"], stdout=subprocess.PIPE,
                                                 stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True)
                threading.Thread(target=self._listen, args=(self.listener,), daemon=True).start()
        return self

    def __exit__(self, *_):
        if self.listener:
            self.listener.terminate()
            self.listener.wait()

    def _listen(self, listener):
        self._ask()
        for line in listener.stdout:
            if "LockedHint" in line:  # of any session: which one is ours is asked anew
                self._ask()

    def _ask(self):
        try:
            said = subprocess.run(["loginctl", "show-session", os.environ.get("XDG_SESSION_ID") or "auto", "-p", "LockedHint", "--value"],
                                  capture_output=True, text=True, timeout=5)
            self.on = said.stdout.strip() == "yes"
        except (OSError, subprocess.SubprocessError):
            self.on = False


def reader():
    """An iterator over (monitors, pictures, at) as in Seen, that waits until there may be another one. None: nothing can be seen now, as another desktop
    is in front. Raises RuntimeError with a message for the user where the system does not show it."""
    if sys.platform == "win32":
        return _windows()
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        raise RuntimeError(WAYLAND)
    return _x11()


# X11

_P, _U32, _I32, _U16, _I16, _U8, _INT = (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int32, ctypes.c_uint16, ctypes.c_int16, ctypes.c_uint8, ctypes.c_int)


class _Cookie(ctypes.Structure):
    _fields_ = [("sequence", ctypes.c_uint)]


class _Screens(ctypes.Structure):  # xcb_screen_iterator_t
    _fields_ = [("screen", ctypes.POINTER(_U32)), ("left", _INT), ("index", _INT)]


class _Transform(ctypes.Structure):  # xcb_render_transform_t, in 1/65536
    _fields_ = [("matrix", _I32 * 9)]


class _Extension(ctypes.Structure):
    _fields_ = [("name", ctypes.c_char_p), ("id", _INT)]


class _Request(ctypes.Structure):  # xcb_protocol_request_t
    _fields_ = [("count", ctypes.c_size_t), ("extension", ctypes.POINTER(_Extension)), ("opcode", _U8), ("void", _U8)]


class _Part(ctypes.Structure):  # struct iovec
    _fields_ = [("start", _P), ("length", ctypes.c_size_t)]


def _libraries():
    """The functions of XCB that are needed, by name without "xcb_". They come with Qt's own needs."""
    found = {}
    for library, functions in {
            "xcb": (("connect", _P, [ctypes.c_char_p, _P]), ("connection_has_error", _INT, [_P]), ("disconnect", None, [_P]), ("get_setup", _P, [_P]),
                    ("setup_roots_iterator", _Screens, [_P]), ("generate_id", _U32, [_P]), ("flush", _INT, [_P]), ("get_file_descriptor", _INT, [_P]),
                    ("get_image", _Cookie, [_P, _U8, _U32, _I16, _I16, _U16, _U16, _U32]), ("get_image_reply", _P, [_P, _Cookie, _P]),
                    ("create_pixmap", _Cookie, [_P, _U8, _U32, _U32, _U16, _U16]), ("free_pixmap", _Cookie, [_P, _U32]), ("poll_for_event", _P, [_P]),
                    ("send_request", ctypes.c_uint, [_P, _INT, _P, _P]), ("wait_for_reply", _P, [_P, ctypes.c_uint, _P]), ("get_extension_data", _P, [_P, _P])),
            "xcb-render": (("render_query_pict_formats", _Cookie, [_P]), ("render_query_pict_formats_reply", _P, [_P, _Cookie, _P]),
                           ("render_create_picture", _Cookie, [_P, _U32, _U32, _U32, _U32, _P]), ("render_free_picture", _Cookie, [_P, _U32]),
                           ("render_set_picture_transform", _Cookie, [_P, _U32, _Transform]),
                           ("render_set_picture_filter", _Cookie, [_P, _U32, _U16, ctypes.c_char_p, _U32, _P]),
                           ("render_composite", _Cookie, [_P, _U8, _U32, _U32, _U32, *[_I16] * 6, _U16, _U16])),
            "xcb-randr": (("randr_get_monitors", _Cookie, [_P, _U32, _U8]), ("randr_get_monitors_reply", _P, [_P, _Cookie, _P]))}.items():
        name = ctypes.util.find_library(library)
        if not name:
            raise RuntimeError(NEEDS)
        loaded = ctypes.CDLL(name)
        for function, result, arguments in functions:
            one = found[function] = getattr(loaded, "xcb_" + function)
            one.restype, one.argtypes = result, arguments
    return found


class _X:
    """One connection to the X server."""
    def __init__(self):
        self.x, self.free = _libraries(), ctypes.CDLL(None).free
        self.free.argtypes, self.small = [_P], {}  # small: {Monitor: its (source, target, pixmap)}
        self.c = self.x["connect"](None, None)  # never NULL
        try:
            self.alive()
            root = self.x["setup_roots_iterator"](self.x["get_setup"](self.c)).screen
            self.root, self.visual = root[0], root[8]
            self.formats()
            self.changes = self.listen()
        except BaseException:
            self.close()
            raise

    def close(self):
        self.x["disconnect"](self.c)

    def alive(self):
        if self.x["connection_has_error"](self.c):
            raise RuntimeError(NEEDS)

    def reply(self, pointer):
        """What an answer holds after its first 32 bytes, and those."""
        if not pointer:
            raise RuntimeError(NEEDS)
        head = ctypes.string_at(pointer, 32)
        body = ctypes.string_at(pointer + 32, 4 * struct.unpack_from("I", head, 4)[0])
        self.free(pointer)
        return head, body

    def formats(self):
        """The RENDER format of the screen, and one of 8 bits for each color whatever the screen has."""
        head, body = self.reply(self.x["render_query_pict_formats_reply"](self.c, self.x["render_query_pict_formats"](self.c), None))
        count, screens = struct.unpack_from("2I", head, 8)
        self.plain, self.format, at = 0, 0, 28 * count
        for i in range(count):
            number, kind, depth, *shifts = struct.unpack_from("IBBxx8H", body, 28 * i)
            if (kind, depth, shifts[:6]) == (1, 24, [16, 255, 8, 255, 0, 255]):
                self.plain = number
        for _ in range(screens):
            depths, at = struct.unpack_from("I", body, at)[0], at + 8
            for _ in range(depths):
                visuals, at = struct.unpack_from("2xH", body, at)[0], at + 8
                for _ in range(visuals):
                    visual, number = struct.unpack_from("2I", body, at)
                    self.format, at = number if visual == self.visual else self.format, at + 8
        if not self.plain or not self.format:
            raise RuntimeError(NEEDS)

    def monitors(self):
        head, body = self.reply(self.x["randr_get_monitors_reply"](self.c, self.x["randr_get_monitors"](self.c, self.root, 1), None))
        found, at = [], 0
        for _ in range(struct.unpack_from("I", head, 12)[0]):
            outputs, x, y, width, height, wide, high = struct.unpack_from("6xHhhHHII", body, at)
            at += 24 + 4 * outputs
            if width and height:
                found.append(Monitor(x, y, width, height, wide, high))
        return tuple(sorted(found, key=lambda m: (m.x, m.y)))

    def damage(self, opcode, data, answered=False):
        """A request of the DAMAGE extension, for which many systems have no library."""
        kept, parts = ctypes.create_string_buffer(struct.pack("4x") + data, 4 + len(data)), (_Part * 4)()  # two spare ones, as XCB wants them, before the request
        parts[2] = _Part(ctypes.cast(kept, _P), len(kept))
        said = self.x["send_request"](self.c, 0, ctypes.byref(parts, 2 * ctypes.sizeof(_Part)), ctypes.byref(_Request(1, ctypes.pointer(self.extension), opcode, not answered)))
        return self.reply(self.x["wait_for_reply"](self.c, said, None)) if answered else None

    def listen(self):
        """Have the server say when anything on the screen changed. The number of what listens, or None if it can't."""
        self.extension = _Extension(b"DAMAGE", 0)
        about = self.x["get_extension_data"](self.c, ctypes.byref(self.extension))
        if not about or not ctypes.string_at(about, 9)[8]:
            return None
        self.damage(0, struct.pack("2I", 1, 1), True)  # its version has to be asked for first
        number = self.x["generate_id"](self.c)
        self.damage(1, struct.pack("2IB3x", number, self.root, 3))  # 3: once, until it is told that this was seen
        self.x["flush"](self.c)
        return number

    def changed(self):
        """Whether there was word of a change, and forget it."""
        any_ = False
        while event := self.x["poll_for_event"](self.c):
            any_ |= ctypes.string_at(event, 1)[0] > 1  # 0 is an error, as from a monitor that has just gone
            self.free(event)
        self.alive()
        if any_:
            self.damage(3, struct.pack("3I", self.changes, 0, 0))  # before the picture is read, so that nothing is missed
        return any_

    def shrink(self, monitor):
        """Ask for its small picture. The server takes the mean of four pixels for each of it."""
        columns, rows = monitor.grid
        if monitor not in self.small:
            pixmap, source, target = (self.x["generate_id"](self.c) for _ in range(3))
            self.x["create_pixmap"](self.c, 24, pixmap, self.root, columns, rows)
            self.x["render_create_picture"](self.c, source, self.root, self.format, 256, (_U32 * 1)(1))  # with the windows on it
            self.x["render_create_picture"](self.c, target, pixmap, self.plain, 0, None)
            across, down = monitor.width / columns, monitor.height / rows
            self.x["render_set_picture_transform"](self.c, source, _Transform((_I32 * 9)(
                round(across * 65536), 0, monitor.x << 16, 0, round(down * 65536), monitor.y << 16, 0, 0, 65536)))
            self.x["render_set_picture_filter"](self.c, source, 8, b"bilinear", 0, None)
            self.small[monitor] = source, target, pixmap
        source, target, pixmap = self.small[monitor]
        self.x["render_composite"](self.c, 1, source, 0, target, 0, 0, 0, 0, 0, 0, columns, rows)
        return self.x["get_image"](self.c, 2, pixmap, 0, 0, columns, rows, 0xFFFFFFFF)

    def forget(self, monitors):
        for monitor in self.small.keys() - set(monitors):
            source, target, pixmap = self.small.pop(monitor)
            self.x["render_free_picture"](self.c, source), self.x["render_free_picture"](self.c, target), self.x["free_pixmap"](self.c, pixmap)

    def pictures(self, monitors):
        asked, found = [self.shrink(monitor) for monitor in monitors], []  # all on their way before one is waited for
        for monitor, cookie in zip(monitors, asked):
            pointer, (columns, rows) = self.x["get_image_reply"](self.c, cookie, None), monitor.grid
            if not pointer:
                self.alive()
                found.append(bytes(4 * columns * rows))
                continue
            found.append(ctypes.string_at(pointer + 32, 4 * columns * rows))
            self.free(pointer)
        return tuple(found)


def _x11():
    x = _X()  # here, so that what is wrong is said at once and not with the first picture
    return _reading(x)


def _reading(x):
    try:
        ready, looked, monitors, found = select.poll(), -1e9, (), None
        ready.register(x.x["get_file_descriptor"](x.c), select.POLLIN)
        while True:
            if x.changes and found and not x.changed():
                x.x["flush"](x.c)
                ready.poll(500)  # ms, and look whether to stop
                if not x.changed() and time.monotonic() - looked <= MONITORS:
                    yield found
                    continue
            elif found and not x.changes:
                time.sleep(ASKING)
            now = time.monotonic()
            if now - looked > MONITORS:
                looked, monitors = now, x.monitors()
                x.forget(monitors)
            at = time.monotonic()
            found = monitors, x.pictures(monitors), at
            yield found
    finally:
        x.close()


# Windows

def _windows():
    return _copying(_Gdi())


def _copying(gdi):
    looked, before, still, monitors = -1e9, None, 0., ()
    try:
        while True:
            now = time.monotonic()
            if now - looked > MONITORS:
                looked, monitors = now, gdi.monitors()
            pictures = gdi.pictures(monitors)
            found = (monitors, pictures, now) if pictures else None
            if (found and found[:2]) != (before and before[:2]):
                before, still = found, now
            yield found
            time.sleep(CALM[1] if now - still > CALM[0] or not found else ASKING)
    finally:
        gdi.close()


class _Gdi:
    """ponytail: the oldest way that Windows has. Each time costs it some milliseconds; Desktop Duplication is cheaper and says when something changed,
    but needs a library in C. Take that if this is too slow for somebody."""
    def __init__(self):
        from ctypes import wintypes as w
        self.w, self.user, self.gdi = w, ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("gdi32", use_last_error=True)
        for library, name, result, arguments in (
                (self.user, "GetDC", w.HDC, [w.HWND]), (self.user, "ReleaseDC", _INT, [w.HWND, w.HDC]), (self.user, "SetThreadDpiAwarenessContext", _P, [_P]),
                (self.user, "OpenInputDesktop", _P, [w.DWORD, w.BOOL, w.DWORD]), (self.user, "CloseDesktop", w.BOOL, [_P]),
                (self.gdi, "CreateDCW", w.HDC, [w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, _P]), (self.gdi, "DeleteDC", w.BOOL, [w.HDC]),
                (self.gdi, "GetDeviceCaps", _INT, [w.HDC, _INT]), (self.gdi, "CreateCompatibleDC", w.HDC, [w.HDC]),
                (self.gdi, "CreateDIBSection", w.HBITMAP, [w.HDC, _P, w.UINT, ctypes.POINTER(_P), w.HANDLE, w.DWORD]),
                (self.gdi, "SelectObject", w.HGDIOBJ, [w.HDC, w.HGDIOBJ]), (self.gdi, "DeleteObject", w.BOOL, [w.HGDIOBJ]),
                (self.gdi, "SetStretchBltMode", _INT, [w.HDC, _INT]), (self.gdi, "GdiFlush", w.BOOL, []),
                (self.gdi, "StretchBlt", w.BOOL, [w.HDC, *[_INT] * 4, w.HDC, *[_INT] * 4, w.DWORD])):
            function = getattr(library, name)
            function.restype, function.argtypes = result, arguments
        self.user.SetThreadDpiAwarenessContext(-4)  # real pixels, also on an enlarged screen
        self.memory, self.bitmaps = self.gdi.CreateCompatibleDC(None), {}  # bitmaps: {(columns, rows): (its handle, where its pixels are)}
        self.gdi.SetStretchBltMode(self.memory, 3)  # COLORONCOLOR: one pixel for each. The mean of all takes many times as long

    def monitors(self):
        w, found = self.w, []

        class About(ctypes.Structure):  # MONITORINFOEXW
            _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD), ("name", w.WCHAR * 32)]

        def each(handle, *_):
            about = About(size=ctypes.sizeof(About))
            if self.user.GetMonitorInfoW(w.HMONITOR(handle), ctypes.byref(about)):
                dc = self.gdi.CreateDCW(about.name, about.name, None, None)
                wide, high = (self.gdi.GetDeviceCaps(dc, number) if dc else 0 for number in (4, 6))  # HORZSIZE, VERTSIZE
                if dc:
                    self.gdi.DeleteDC(dc)
                a = about.all
                found.append(Monitor(a.left, a.top, a.right - a.left, a.bottom - a.top, wide, high))
            return 1
        self.user.EnumDisplayMonitors(None, None, ctypes.WINFUNCTYPE(w.BOOL, w.HMONITOR, w.HDC, ctypes.POINTER(w.RECT), w.LPARAM)(each), 0)
        return tuple(sorted(found, key=lambda m: (m.x, m.y)))

    def pictures(self, monitors):
        """Or None while the lock screen or a question for rights is in front."""
        desktop = self.user.OpenInputDesktop(0, False, 1)
        if not desktop:
            return None
        self.user.CloseDesktop(desktop)
        screen, found = self.user.GetDC(None), []
        try:
            for monitor in monitors:
                columns, rows = monitor.grid
                if (columns, rows) not in self.bitmaps:
                    head, pixels = struct.pack("IiiHHIIiiII", 40, columns, -rows, 1, 32, 0, 0, 0, 0, 0, 0), _P()  # -rows: from the top
                    self.bitmaps[columns, rows] = self.gdi.CreateDIBSection(None, head, 0, ctypes.byref(pixels), None, 0), pixels
                bitmap, pixels = self.bitmaps[columns, rows]
                if not bitmap:
                    return None
                before = self.gdi.SelectObject(self.memory, bitmap)
                done = self.gdi.StretchBlt(self.memory, 0, 0, columns, rows, screen, monitor.x, monitor.y, monitor.width, monitor.height, 0x00CC0020)  # SRCCOPY
                self.gdi.GdiFlush()
                found.append(ctypes.string_at(pixels, 4 * columns * rows) if done else None)
                self.gdi.SelectObject(self.memory, before)
        finally:
            self.user.ReleaseDC(None, screen)
        return tuple(found) if found and all(found) else None

    def close(self):
        for bitmap, _ in self.bitmaps.values():
            self.gdi.DeleteObject(bitmap)
        self.gdi.DeleteDC(self.memory)
