"""The keyboard as the system reports it: which keys are down, and every press and release.

Keys come as LED positions, without text and without history. Read them only while something needs them."""
import collections
import ctypes
import ctypes.util
import os
import re
import sys
import threading
import time
import weakref

from .layout import WINDOWS_KEYS, X11_KEYS
from .scene import BLACKWIDOW_V4

WINDOWS = sys.platform == "win32"


def x11():
    """The X library and a new connection to the display."""
    name = ctypes.util.find_library("X11")
    if not name:
        raise RuntimeError("Key presses need an X11 session.")
    x = ctypes.CDLL(name)
    x.XOpenDisplay.restype = ctypes.c_void_p
    x.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    x.XDefaultRootWindow.restype = ctypes.c_ulong
    x.XCloseDisplay.argtypes = [ctypes.c_void_p]
    display = x.XOpenDisplay(None)
    if not display:
        raise RuntimeError("Key presses need an X11 session.")
    return x, display


def key_reader():
    """Return a function giving the LED positions held down now. No text, no history."""
    if WINDOWS:
        state = ctypes.windll.user32.GetAsyncKeyState
        return lambda: {place for vk, place in WINDOWS_KEYS.items() if state(vk) & 0x8000}
    if os.environ.get("XDG_SESSION_TYPE") == "wayland":
        raise RuntimeError("Wayland hides key presses from apps. Log in with 'Ubuntu on Xorg' for this effect.")
    x, display = x11()
    held = ctypes.create_string_buffer(32)

    def read():
        x.XQueryKeymap(display, held)
        return {place for code, place in X11_KEYS.items() if held.raw[code >> 3] >> (code & 7) & 1}
    # X allows 256 connections, so close this one with its reader. Not at exit, when a thread may still be reading.
    weakref.finalize(read, x.XCloseDisplay, display).atexit = False
    return read


class _RawEvent(ctypes.Structure):  # XIRawEvent, of which XGenericEventCookie shares the start
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("sent", ctypes.c_int),
                ("display", ctypes.c_void_p), ("extension", ctypes.c_int), ("evtype", ctypes.c_int),
                ("time", ctypes.c_ulong), ("device", ctypes.c_int), ("source", ctypes.c_int), ("detail", ctypes.c_int)]


class _Cookie(ctypes.Structure):
    _fields_ = [*_RawEvent._fields_[:6], ("cookie", ctypes.c_uint), ("data", ctypes.POINTER(_RawEvent)),
                ("rest", ctypes.c_long * 24)]


class _Selection(ctypes.Structure):  # XIEventMask
    _fields_ = [("device", ctypes.c_int), ("length", ctypes.c_int), ("mask", ctypes.c_void_p)]


class _Info(ctypes.Structure):  # XIDeviceInfo
    _fields_ = [("device", ctypes.c_int), ("name", ctypes.c_char_p), ("use", ctypes.c_int), ("attachment", ctypes.c_int),
                ("enabled", ctypes.c_int), ("classes", ctypes.c_int), ("list", ctypes.c_void_p)]


INSIDE = "inside"  # the keyboard that is part of the computer


def boards(path="/proc/bus/input/devices"):
    """{name of an input device: its USB id like "1532:0287", or INSIDE}. Empty where the system has no such list."""
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            text = file.read()
    except OSError:
        return {}
    found = re.findall(r'^I: Bus=(\w+) Vendor=(\w+) Product=(\w+).*\nN: Name="(.*)"$', text, re.M)
    return {name: f"{vendor}:{product}" if bus in ("0003", "0005") else INSIDE for bus, vendor, product, name in found}  # USB, Bluetooth


def presses():
    """A function giving [(LED position, keyboard as in boards(), or "" if nobody knows)] pressed since its last call."""
    raw = _raw_events()
    if raw:
        take, names = raw

        def read():
            down = [(place, source) for _, place, pressed, source in take() if pressed]
            if not down:
                return []
            known, ids = names(), boards()  # now, as a keyboard may have come or gone
            return [(place, ids.get(known.get(source), "")) for place, source in down]
        return read
    held = key_reader()
    before = held()

    def compare():
        nonlocal before
        now, old = held(), before
        before = now
        return [(place, "") for place in now - old]
    return compare


def _raw_events():
    """X11: a function giving every press and release since its last call, and one giving the names of all
    input devices by number. None without XInput 2.

    The server queues them with its own 1 ms clock and without auto-repeat, so reading late loses nothing."""
    name = ctypes.util.find_library("Xi")
    if WINDOWS or not name:
        return None
    x, display = x11()
    xi = ctypes.CDLL(name)
    xi.XIQueryVersion.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_int)] * 2
    xi.XISelectEvents.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_int]
    x.XQueryExtension.argtypes = [ctypes.c_void_p, ctypes.c_char_p] + [ctypes.POINTER(ctypes.c_int)] * 3
    xi.XIQueryDevice.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    xi.XIQueryDevice.restype = ctypes.POINTER(_Info)
    xi.XIFreeDeviceInfo.argtypes = [ctypes.c_void_p]
    x.XPending.argtypes = [ctypes.c_void_p]
    for function in (x.XNextEvent, x.XGetEventData, x.XFreeEventData):
        function.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    extension, major, minor, bits = ctypes.c_int(), ctypes.c_int(2), ctypes.c_int(1), (ctypes.c_ubyte * 2)(0, 0x60)
    selection = _Selection(1, 2, ctypes.cast(bits, ctypes.c_void_p))  # key press and release of every keyboard
    if (not x.XQueryExtension(display, b"XInputExtension", ctypes.byref(extension), ctypes.byref(ctypes.c_int()),
                              ctypes.byref(ctypes.c_int()))
            or xi.XIQueryVersion(display, ctypes.byref(major), ctypes.byref(minor))
            or xi.XISelectEvents(display, x.XDefaultRootWindow(display), ctypes.byref(selection), 1)):
        x.XCloseDisplay(display)
        return None
    x.XFlush.argtypes = [ctypes.c_void_p]
    x.XFlush(display)  # start now, not at the first take()
    event = _Cookie()

    def names():
        # Asking for one device would end the app if it was just unplugged, so ask for all.
        count = ctypes.c_int()
        found = xi.XIQueryDevice(display, 0, ctypes.byref(count))
        result = {found[i].device: found[i].name.decode(errors="replace") for i in range(count.value)}
        xi.XIFreeDeviceInfo(found)
        return result

    def take():
        events = []
        while x.XPending(display):
            x.XNextEvent(display, ctypes.byref(event))
            if event.type == 35 and event.extension == extension.value and x.XGetEventData(display, ctypes.byref(event)):
                raw = event.data.contents
                if raw.detail in X11_KEYS:
                    events.append((raw.time, X11_KEYS[raw.detail], raw.evtype == 13, raw.source))
                x.XFreeEventData(display, ctypes.byref(event))
        return events
    weakref.finalize(take, x.XCloseDisplay, display).atexit = False
    return take, names


class KeyEvents:
    """Every press and release, for the key tester. Close it after use.

    take() gives (milliseconds, LED position, is down, other): `other` names the keyboard if it is not the one this
    app is for. Exact on X11. On Windows, or without XInput, a thread compares the held keys every 5 ms instead, so
    a release and press within one interval look like nothing happened, and nobody knows which keyboard it was.
    `apart` says whether this keyboard is there and can be told from others.
    Raises RuntimeError where keys can't be read."""
    def __init__(self):
        self.held, self._raw = key_reader(), _raw_events()
        self.exact = bool(self._raw)
        self.apart = self.exact and any(BLACKWIDOW_V4.name in name for name in self._raw[1]().values())
        self.stop = threading.Event()
        self.queue = collections.deque(maxlen=4096)
        if not self.exact:
            threading.Thread(target=self._poll, args=(key_reader(),), daemon=True).start()

    def take(self):
        if not self.exact:
            return [self.queue.popleft() for _ in range(len(self.queue))]
        read, names = self._raw
        events = read()
        if events:
            names = names()  # now, as a keyboard may have come or gone
            ours = {number for number, name in names.items() if BLACKWIDOW_V4.name in name}
            self.apart = bool(ours)
            events = [(ms, place, down, names.get(source, "another keyboard") if ours and source not in ours else "")
                      for ms, place, down, source in events]
        return events

    def _poll(self, read):
        before = read()
        while not self.stop.is_set():
            time.sleep(.005)  # finer than Event.wait on Windows
            now, ms = read(), round(time.monotonic() * 1000)
            self.queue.extend([(ms, place, False, "") for place in before - now]
                              + [(ms, place, True, "") for place in now - before])
            before = now

    def close(self):
        self.stop.set()
        self.held = self._raw = None
