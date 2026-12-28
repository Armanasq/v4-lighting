"""Where the mouse pointer is, for effects that follow it. Only the place: no buttons, no clicks, not what lies under it.
It is asked for while such an effect shows and at no other time, and it is neither kept nor sent anywhere."""
import ctypes
import ctypes.util
import os
import sys
import weakref

AGAIN = 3  # seconds until the system is asked anew after it did not say


class Pointer:
    def __init__(self, watch=None):
        self.watch, self.look, self.trouble, self.next = watch or globals()["watch"], None, "", 0.

    def read(self, now):
        """(x, y), 0 to 1 from the left and the top over all screens together, or None if the system does not say: then `trouble` tells the user."""
        if not self.look and now < self.next:
            return None
        try:
            self.look = self.look or self.watch()
            place, self.trouble = self.look(), ""
            return place
        except RuntimeError as error:
            self.look, self.trouble, self.next = None, str(error), now + AGAIN
            return None

    def close(self):
        """Nothing follows it any more."""
        self.look, self.trouble, self.next = None, "", 0.


def watch():
    """A function giving the place as Pointer.read() does. Both raise RuntimeError with a message for the user where the system does not say it."""
    return _windows() if sys.platform == "win32" else _x11()


def share(x, y, left, top, width, height):
    """The place on the screens as 0 to 1. The last pixel is 1, so that the pointer can reach both ends."""
    return min(max((x - left) / max(width - 1, 1), 0.), 1.), min(max((y - top) / max(height - 1, 1), 0.), 1.)


class _Answer(ctypes.Structure):  # xcb_query_pointer_reply_t
    _fields_ = [("type", ctypes.c_uint8), ("same", ctypes.c_uint8), ("sequence", ctypes.c_uint16), ("length", ctypes.c_uint32), ("root", ctypes.c_uint32),
                ("child", ctypes.c_uint32), ("x", ctypes.c_int16), ("y", ctypes.c_int16), ("rest", ctypes.c_uint8 * 8)]


class _Size(ctypes.Structure):  # xcb_get_geometry_reply_t
    _fields_ = [("type", ctypes.c_uint8), ("depth", ctypes.c_uint8), ("sequence", ctypes.c_uint16), ("length", ctypes.c_uint32), ("root", ctypes.c_uint32),
                ("x", ctypes.c_int16), ("y", ctypes.c_int16), ("width", ctypes.c_uint16), ("height", ctypes.c_uint16), ("rest", ctypes.c_uint8 * 4)]


class _Screens(ctypes.Structure):  # xcb_screen_iterator_t
    _fields_ = [("screen", ctypes.POINTER(ctypes.c_uint32)), ("left", ctypes.c_int), ("index", ctypes.c_int)]


class _Cookie(ctypes.Structure):
    _fields_ = [("sequence", ctypes.c_uint)]


def _x11():
    """Through XCB, on which Xlib itself stands: when the X server goes, Xlib ends the process and this only gets no answer."""
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        raise RuntimeError("Wayland does not let apps see where the mouse pointer is, so the lights cannot follow it. "
                           "Log in with 'Ubuntu on Xorg' to use this.")
    trouble = "Seeing where the mouse pointer is needs an X11 session."
    name = ctypes.util.find_library("xcb")
    if not name:
        raise RuntimeError(trouble)
    x, free = ctypes.CDLL(name), ctypes.CDLL(None).free
    free.argtypes, address = [ctypes.c_void_p], ctypes.c_void_p
    for function, result, arguments in (
            ("connect", address, [ctypes.c_char_p, address]), ("connection_has_error", ctypes.c_int, [address]), ("disconnect", None, [address]),
            ("get_setup", address, [address]), ("setup_roots_iterator", _Screens, [address]),
            ("query_pointer", _Cookie, [address, ctypes.c_uint32]), ("query_pointer_reply", ctypes.POINTER(_Answer), [address, _Cookie, address]),
            ("get_geometry", _Cookie, [address, ctypes.c_uint32]), ("get_geometry_reply", ctypes.POINTER(_Size), [address, _Cookie, address])):
        found = getattr(x, "xcb_" + function)
        found.restype, found.argtypes = result, arguments
    connection = x.xcb_connect(None, None)  # never NULL
    if x.xcb_connection_has_error(connection):
        x.xcb_disconnect(connection)
        raise RuntimeError(trouble)
    root = x.xcb_setup_roots_iterator(x.xcb_get_setup(connection)).screen[0]

    def read():
        # The root window is as large as all screens together and holds them as they are laid out. Asked each time, as screens come and go
        asked = x.xcb_query_pointer(connection, root), x.xcb_get_geometry(connection, root)  # both on their way before one is waited for
        at, size = x.xcb_query_pointer_reply(connection, asked[0], None), x.xcb_get_geometry_reply(connection, asked[1], None)
        try:
            if not at or not size:
                raise RuntimeError(trouble)
            return share(at.contents.x, at.contents.y, 0, 0, size.contents.width, size.contents.height)
        finally:
            free(at)
            free(size)
    weakref.finalize(read, x.xcb_disconnect, connection).atexit = False
    return read


def _windows():
    from ctypes import wintypes as w
    user, point = ctypes.WinDLL("user32"), w.POINT()
    user.GetCursorPos.argtypes, user.GetSystemMetrics.argtypes = [ctypes.POINTER(w.POINT)], [ctypes.c_int]

    def read():
        if not user.GetCursorPos(point):
            return None  # the lock screen or a question for rights is in front
        return share(point.x, point.y, *(user.GetSystemMetrics(number) for number in (76, 77, 78, 79)))  # the rectangle around all screens
    return read
