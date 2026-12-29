"""The keyboard as the system reports it: which keys are down, and every press and release.

Keys come as LED positions, without text and without history. Read them only while something needs them."""
import ctypes
import ctypes.util
import functools
import os
import re
import select
import sys
import weakref

from .layout import TYPING, WINDOWS_KEYS, X11_KEYS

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


def _user32():
    user = ctypes.WinDLL("user32")  # its own, as the types are set on it
    user.GetAsyncKeyState.restype = ctypes.c_short
    user.GetForegroundWindow.restype = user.GetKeyboardLayout.restype = ctypes.c_void_p
    user.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user.GetKeyboardLayout.argtypes = [ctypes.c_uint32]
    user.MapVirtualKeyExW.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    return user


def _windows_reader(user):
    """key_reader() on Windows, which names a key by what the layout types there: on a French keyboard the key at the place of Q is "A"."""
    typed = set(TYPING.values())
    rest = [(vk, place) for vk, place in WINDOWS_KEYS.items() if place not in typed]  # these are the same in every layout

    @functools.lru_cache(maxsize=8)
    def table(layout):
        return [(user.MapVirtualKeyExW(scan, 1, layout), place) for scan, place in TYPING.items()] + rest  # 1: scan code to virtual key

    def read():
        # The layout of the window in front, as each can have its own
        layout = user.GetKeyboardLayout(user.GetWindowThreadProcessId(user.GetForegroundWindow(), None)) or user.GetKeyboardLayout(0)
        return {place for vk, place in table(layout) if vk and user.GetAsyncKeyState(vk) & 0x8000}
    return read


def key_reader():
    """Return a function giving the LED positions held down now. No text, no history."""
    if WINDOWS:
        return _windows_reader(_user32())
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
    """A function giving [(LED position, keyboard as in boards(), or "" if nobody knows)] pressed since its last call. Where the system says
    when something comes, it has wait(seconds): returns then, or after this time. Only after a call that gave nothing, as that has read all."""
    raw = raw_events()
    if raw:
        take, names = raw

        def read():
            down = [(place, source) for _, place, pressed, source in take() if pressed]
            if not down:
                return []
            known, ids = names(), boards()  # now, as a keyboard may have come or gone
            return [(place, ids.get(known.get(source), "")) for place, source in down]
        read.wait = take.wait
        return read
    held = key_reader()
    before = held()

    def compare():
        nonlocal before
        now, old = held(), before
        before = now
        return [(place, "") for place in now - old]
    return compare


def raw_events():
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
    x.XPending.argtypes = x.XConnectionNumber.argtypes = [ctypes.c_void_p]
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
    poll = select.poll()
    poll.register(x.XConnectionNumber(display), select.POLLIN)
    take.wait = lambda seconds: poll.poll(1000 * seconds)
    weakref.finalize(take, x.XCloseDisplay, display).atexit = False
    return take, names
