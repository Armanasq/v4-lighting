"""Which app is in front, whether it fills the screen, and which apps have open windows. Linux names an app by its window class,
Windows by its program file."""
import ctypes
import ctypes.util
import ntpath
import os
import sys
import threading

OWN = "V4-lighting"  # our own window: its class on Linux, and what we call our own process on Windows
ALONE = threading.Lock()  # Xlib has one error handler for the whole process, and two threads ask here


def watch():
    """Return three functions: one gives the app in front or None, the next all apps with a window, and the last whether the window in front fills its screen.

    Raises RuntimeError with a message for the user where the system does not allow it."""
    return _windows() if sys.platform == "win32" else _x11()


def _x11():
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        raise RuntimeError("Wayland does not let apps see which window is in front, so the lights cannot follow it. "
                           "Log in with 'Ubuntu on Xorg' to use this.")
    name = ctypes.util.find_library("X11")
    x = ctypes.CDLL(name) if name else None
    if x:
        x.XOpenDisplay.argtypes, x.XOpenDisplay.restype = [ctypes.c_char_p], ctypes.c_void_p
    display = x and x.XOpenDisplay(None)
    if not display:
        raise RuntimeError("Seeing which app is in front needs an X11 session.")
    long, integer, pointer = ctypes.c_ulong, ctypes.c_int, ctypes.POINTER
    x.XDefaultRootWindow.argtypes, x.XDefaultRootWindow.restype = [ctypes.c_void_p], long
    x.XInternAtom.argtypes, x.XInternAtom.restype = [ctypes.c_void_p, ctypes.c_char_p, integer], long
    x.XSetErrorHandler.argtypes, x.XSetErrorHandler.restype = [ctypes.c_void_p], ctypes.c_void_p
    x.XFree.argtypes = [ctypes.c_void_p]
    x.XGetWindowProperty.argtypes = [
        ctypes.c_void_p, long, long, ctypes.c_long, ctypes.c_long, integer, long, pointer(long), pointer(integer),
        pointer(long), pointer(long), pointer(ctypes.c_void_p)]
    root = x.XDefaultRootWindow(display)
    active, listed = (x.XInternAtom(display, name, False) for name in (b"_NET_ACTIVE_WINDOW", b"_NET_CLIENT_LIST"))
    state, full = (x.XInternAtom(display, name, False) for name in (b"_NET_WM_STATE", b"_NET_WM_STATE_FULLSCREEN"))
    ignore = ctypes.CFUNCTYPE(integer, ctypes.c_void_p, ctypes.c_void_p)(lambda *_: 0)

    def read(window, atom, bits):
        kind, width, count, rest, data = long(), integer(), long(), long(), ctypes.c_void_p()
        # A window can close before it is asked, and Xlib's own handler would then end the process.
        # Only set around this call, which waits for its answer, because Qt has a handler too.
        with ALONE:
            before = x.XSetErrorHandler(ignore)
            failed = x.XGetWindowProperty(display, window, atom, 0, 1024, False, 0, kind, width, count, rest, data)
            x.XSetErrorHandler(before)
        if failed or not data:
            return b""
        size = ctypes.sizeof(long) if bits == 32 else 1  # Xlib gives 32-bit values as longs
        found = ctypes.string_at(data, count.value * size) if width.value == bits else b""
        x.XFree(data)
        return found

    def windows(atom, of=root):
        return memoryview(read(of, atom, 32)).cast("L")

    def app(window):
        instance, _, rest = read(window, 67, 8).partition(b"\0")  # 67 is WM_CLASS
        return (rest.split(b"\0")[0] or instance).decode("utf-8", "replace")[:255] or None

    def front():
        window = next(iter(windows(active)), 0)
        return app(window) if window else None

    def filled():  # ponytail: on whichever screen. With two, ask for the one with the strip if a film on the other should not count
        window = next(iter(windows(active)), 0)
        return bool(window) and full in windows(state, window)
    return front, lambda: {name for name in map(app, windows(listed)) if name and name != OWN}, filled


def _windows():
    from ctypes import wintypes as w
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    visit = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.GetForegroundWindow.restype = w.HWND
    user.GetWindowThreadProcessId.argtypes = [w.HWND, w.LPDWORD]
    user.IsWindowVisible.argtypes = user.GetWindowTextLengthW.argtypes = [w.HWND]
    user.EnumWindows.argtypes = [visit, w.LPARAM]
    kernel.OpenProcess.argtypes, kernel.OpenProcess.restype = [w.DWORD, w.BOOL, w.DWORD], w.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, w.LPDWORD]
    kernel.CloseHandle.argtypes = [w.HANDLE]

    def owner(window):
        process = w.DWORD()
        user.GetWindowThreadProcessId(window, process)
        return process.value

    def app(process):
        if process == os.getpid():
            return OWN
        handle = kernel.OpenProcess(0x1000, False, process)  # enough for the name, also of elevated programs
        if not handle:
            return None
        path, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        found = kernel.QueryFullProcessImageNameW(handle, 0, path, size)
        kernel.CloseHandle(handle)
        return ntpath.basename(path.value) if found else None

    def front():
        window = user.GetForegroundWindow()
        return app(owner(window)) if window else None

    def everything():
        processes = set()

        def add(window, _):
            if user.IsWindowVisible(window) and user.GetWindowTextLengthW(window):
                processes.add(owner(window))
            return True
        user.EnumWindows(visit(add), 0)
        return {name for name in map(app, processes) if name and name != OWN}

    def filled():
        said = ctypes.c_int()
        ctypes.WinDLL("shell32").SHQueryUserNotificationState(ctypes.byref(said))
        return said.value in (2, 3, 4)  # QUNS_BUSY: an app fills the screen, _RUNNING_D3D_FULL_SCREEN and _PRESENTATION_MODE
    return front, everything, filled
