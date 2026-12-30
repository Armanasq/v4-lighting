"""Tells the service what Windows is about to do: sleep, end the session, or show another user.

    watch(leave, back, switched, ended, locked)

leave() before the computer sleeps or the session ends, and Windows waits for it for a few seconds; back() after it woke.
switched(True) when this user's session leaves the screen (another user signs in without this one signing out) and switched(False)
when it is back: the lights belong to whoever is at the computer. ended() when the user signs out or the computer shuts down. locked(True) when the computer is locked, and locked(False) when it is open again.
"""
import ctypes
import logging
import sys
import threading

QUERYENDSESSION, ENDSESSION, POWERBROADCAST, SESSIONCHANGE = 0x11, 0x16, 0x218, 0x2B1
SUSPEND, RESUME, RESUME_AUTOMATIC = 4, 7, 18
CONSOLE_CONNECT, CONSOLE_DISCONNECT, REMOTE_CONNECT, REMOTE_DISCONNECT, LOCK, UNLOCK = 1, 2, 3, 4, 7, 8


def handle(message, wparam, leave, back, switched, ended, locked=lambda on: None):
    """What one window message means. Returns the answer to it, or None for Windows to answer."""
    if message == QUERYENDSESSION:
        return 1  # nothing here has a reason to hold the computer up
    if message == ENDSESSION:
        if wparam:  # not if another program stopped the sign-out
            leave()
            ended()
        return 0
    if message == POWERBROADCAST:
        if wparam == SUSPEND:
            leave()
        elif wparam in (RESUME, RESUME_AUTOMATIC):
            back()
        return 1
    if message == SESSIONCHANGE:
        if wparam in (CONSOLE_DISCONNECT, REMOTE_DISCONNECT):
            switched(True)
        elif wparam in (CONSOLE_CONNECT, REMOTE_CONNECT):
            switched(False)
        elif wparam in (LOCK, UNLOCK):
            locked(wparam == LOCK)
        return 0
    return None


def _listen(actions):
    from ctypes import wintypes
    user, kernel = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    wtsapi = ctypes.WinDLL("wtsapi32", use_last_error=True)
    result, proc_type = ctypes.c_ssize_t, ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    class WindowClass(ctypes.Structure):
        _fields_ = [("style", wintypes.UINT), ("proc", proc_type), ("class_extra", ctypes.c_int), ("window_extra", ctypes.c_int),
                    ("instance", wintypes.HINSTANCE), ("icon", wintypes.HICON), ("cursor", wintypes.HANDLE), ("background", wintypes.HBRUSH),
                    ("menu", wintypes.LPCWSTR), ("name", wintypes.LPCWSTR)]

    user.DefWindowProcW.restype, user.DefWindowProcW.argtypes = result, [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user.CreateWindowExW.restype = wintypes.HWND
    user.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, *[ctypes.c_int] * 4,
                                     wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    user.RegisterSuspendResumeNotification.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    wtsapi.WTSRegisterSessionNotification.argtypes = [wintypes.HWND, wintypes.DWORD]
    kernel.GetModuleHandleW.restype = wintypes.HMODULE

    def proc(window, message, wparam, lparam):
        try:
            answer = handle(message, wparam, *actions)
        except Exception:
            logging.exception("Windows said something about power or users, and it could not be followed")
            answer = None
        return user.DefWindowProcW(window, message, wparam, lparam) if answer is None else answer

    procedure = proc_type(proc)  # must live as long as the window does
    instance = kernel.GetModuleHandleW(None)
    made = WindowClass(proc=procedure, instance=instance, name="V4LightingPower")
    user.RegisterClassW(ctypes.byref(made))
    # A hidden window at the top level: one that only takes messages gets none of what is broadcast to all
    window = user.CreateWindowExW(0, made.name, "V4 Lighting", 0, 0, 0, 0, 0, None, None, instance, None)
    if not window:
        raise ctypes.WinError(ctypes.get_last_error())
    user.RegisterSuspendResumeNotification(window, 0)  # also in Modern Standby, which broadcasts nothing
    wtsapi.WTSRegisterSessionNotification(window, 0)  # this session only
    message = wintypes.MSG()
    while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        user.TranslateMessage(ctypes.byref(message))
        user.DispatchMessageW(ctypes.byref(message))


def watch(leave, back, switched, ended, locked):
    """Listen on a thread of its own. Returns the thread, or None where there is no Windows."""
    if sys.platform != "win32":
        return None

    def work():
        try:
            _listen((leave, back, switched, ended, locked))
        except OSError as error:
            logging.warning("Sleep and user changes are not noticed: %s", error)
    thread = threading.Thread(target=work, name="power", daemon=True)
    thread.start()
    return thread
