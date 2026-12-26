"""The icon on Windows: Shell_NotifyIcon, through ctypes.

A hidden window on a thread of its own takes the clicks. Windows tells that window when Explorer starts again ("TaskbarCreated"), and the icon is
added again; while there is no notification area yet, as right after signing in, it is tried every few seconds. The thread is aware of the DPI
of each monitor, so icon and menu are sharp on an enlarged screen.
"""
import ctypes
import logging
import threading
from ctypes import wintypes

from .tray import ASSETS

CLICKED, UPDATE = 0x8001, 0x8002  # messages of our own, from WM_APP on
NULL, DESTROY, CLOSE, CONTEXTMENU, DISPLAYCHANGE, TIMER, LBUTTONDBLCLK, DPICHANGED = 0, 2, 0x10, 0x7B, 0x7E, 0x113, 0x203, 0x2E0
SELECT, KEYSELECT = 0x400, 0x401  # NIN_SELECT and NIN_KEYSELECT: the icon was clicked, or chosen with the keyboard
ADD, MODIFY, DELETE, SETVERSION = 0, 1, 2, 4  # of Shell_NotifyIconW
FLAGS = 0x1 | 0x2 | 0x4 | 0x80  # NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_SHOWTIP
RETRY = 10_000  # ms until an icon that could not be added is tried again
ANY = 0xFFFFFFFF  # ASFW_ANY


class Data(ctypes.Structure):
    """NOTIFYICONDATAW"""
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT), ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT),
                ("hIcon", wintypes.HICON), ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT), ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wintypes.HICON)]


def _libraries():
    user, shell, kernel = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("shell32"), ctypes.WinDLL("kernel32", use_last_error=True)
    window, menu, icon, number, pointer = wintypes.HWND, wintypes.HMENU, wintypes.HICON, ctypes.c_int, ctypes.c_void_p
    message = [window, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    for name, result, arguments in (
            ("DefWindowProcW", ctypes.c_ssize_t, message), ("PostMessageW", wintypes.BOOL, message), ("PostQuitMessage", None, [number]),
            ("CreateWindowExW", window, [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, *[number] * 4, window, menu,
                                         wintypes.HINSTANCE, pointer]),
            ("DestroyWindow", wintypes.BOOL, [window]), ("UnregisterClassW", wintypes.BOOL, [wintypes.LPCWSTR, wintypes.HINSTANCE]),
            ("RegisterWindowMessageW", wintypes.UINT, [wintypes.LPCWSTR]), ("FindWindowW", window, [wintypes.LPCWSTR, wintypes.LPCWSTR]),
            ("SetTimer", ctypes.c_size_t, [window, ctypes.c_size_t, wintypes.UINT, pointer]), ("KillTimer", wintypes.BOOL, [window, ctypes.c_size_t]),
            ("CreatePopupMenu", menu, []), ("DestroyMenu", wintypes.BOOL, [menu]), ("EndMenu", wintypes.BOOL, []),
            ("AppendMenuW", wintypes.BOOL, [menu, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]),
            ("CheckMenuRadioItem", wintypes.BOOL, [menu, *[wintypes.UINT] * 4]), ("SetMenuDefaultItem", wintypes.BOOL, [menu, wintypes.UINT, wintypes.UINT]),
            ("TrackPopupMenuEx", number, [menu, wintypes.UINT, number, number, window, pointer]),
            ("SetForegroundWindow", wintypes.BOOL, [window]), ("AllowSetForegroundWindow", wintypes.BOOL, [wintypes.DWORD]),
            ("GetSystemMetrics", number, [number]), ("GetSystemMetricsForDpi", number, [number, wintypes.UINT]),
            ("GetDpiForWindow", wintypes.UINT, [window]), ("GetDpiForSystem", wintypes.UINT, []), ("SetThreadDpiAwarenessContext", pointer, [pointer]),
            ("LoadImageW", wintypes.HANDLE, [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, number, number, wintypes.UINT]),
            ("CreateIconFromResourceEx", icon, [ctypes.c_char_p, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD, number, number, wintypes.UINT]),
            ("LoadIconW", icon, [wintypes.HINSTANCE, pointer]), ("DestroyIcon", wintypes.BOOL, [icon])):
        function = getattr(user, name)
        function.restype, function.argtypes = result, arguments
    shell.Shell_NotifyIconW.restype, shell.Shell_NotifyIconW.argtypes = wintypes.BOOL, [wintypes.DWORD, ctypes.POINTER(Data)]
    kernel.GetModuleHandleW.restype, kernel.GetModuleHandleW.argtypes = wintypes.HMODULE, [wintypes.LPCWSTR]
    return user, shell, kernel


def _signed(word):
    """A screen coordinate in half of a parameter: left of the main monitor it is negative."""
    return ctypes.c_short(word & 0xFFFF).value


class Icon:
    def __init__(self, tray):
        self.tray, self.window, self.picture, self.added, self.said = tray, None, None, False, False
        self.user, self.shell, self.kernel = _libraries()
        self.error, ready = None, threading.Event()
        self.thread = threading.Thread(target=self._run, args=(ready,), name="tray", daemon=True)
        self.thread.start()
        if not ready.wait(5) or not self.window:
            raise OSError(self.error or "its window could not be made")

    def update(self):
        """What the tray shows, or whether it shows, has changed."""
        if self.window:
            self.user.PostMessageW(self.window, UPDATE, 0, 0)

    def close(self):
        if self.window:
            self.user.PostMessageW(self.window, CLOSE, 0, 0)
            self.thread.join(3)

    # From here on the thread of the icon

    def _run(self, ready):
        user, kernel = self.user, self.kernel
        proc_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class WindowClass(ctypes.Structure):
            _fields_ = [("style", wintypes.UINT), ("proc", proc_type), ("class_extra", ctypes.c_int), ("window_extra", ctypes.c_int),
                        ("instance", wintypes.HINSTANCE), ("icon", wintypes.HICON), ("cursor", wintypes.HANDLE), ("background", wintypes.HBRUSH),
                        ("menu", wintypes.LPCWSTR), ("name", wintypes.LPCWSTR)]

        def proc(window, message, wparam, lparam):
            try:
                if self._message(window, message, wparam, lparam):
                    return 0
            except Exception:
                logging.exception("The icon in the notification area could not do that")
            return user.DefWindowProcW(window, message, wparam, lparam)

        try:
            user.SetThreadDpiAwarenessContext(-4)  # per monitor, version 2: only for this thread, and before its window
            procedure = proc_type(proc)  # must live as long as the window does
            instance = kernel.GetModuleHandleW(None)
            made = WindowClass(proc=procedure, instance=instance, name="V4LightingTray")
            user.RegisterClassW(ctypes.byref(made))
            self.taskbar = user.RegisterWindowMessageW("TaskbarCreated")  # before the window, which may be told at once
            # A window at the top level, never shown: one that only takes messages is not told that the taskbar is back
            self.window = user.CreateWindowExW(0, made.name, "V4 Lighting", 0, 0, 0, 0, 0, None, None, instance, None)
            if not self.window:
                raise ctypes.WinError(ctypes.get_last_error())
        except OSError as error:
            self.error = error
            return
        finally:
            ready.set()
        self._renew()
        message = wintypes.MSG()
        while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user.TranslateMessage(ctypes.byref(message))
            user.DispatchMessageW(ctypes.byref(message))
        user.UnregisterClassW(made.name, instance)
        user.DestroyIcon(self.picture)

    def _message(self, window, message, wparam, lparam):
        """Whether the message is dealt with."""
        if message == CLICKED:
            event = lparam & 0xFFFF
            if event in (SELECT, KEYSELECT, LBUTTONDBLCLK):
                self.user.SetForegroundWindow(window)
                self._select("open")
            elif event == CONTEXTMENU:
                self._menu(_signed(wparam), _signed(wparam >> 16))
        elif message == self.taskbar:  # Explorer started again, or the main screen was enlarged: the icon may be gone
            self._remove()
            self._renew()
        elif message in (UPDATE, TIMER):
            self._apply()
        elif message in (DPICHANGED, DISPLAYCHANGE):
            self._renew()
        elif message == CLOSE:
            self.user.EndMenu()
            self._remove()
            self.user.DestroyWindow(window)
        elif message == DESTROY:
            self.user.PostQuitMessage(0)
        else:
            return False
        return True

    def _select(self, command):
        self.user.AllowSetForegroundWindow(ANY)  # the click was ours, so we may pass the right to come to the front to the window
        self.tray.select(command)

    def _load(self):
        """The picture of the app in the size of the notification area."""
        user = self.user
        taskbar = user.FindWindowW("Shell_TrayWnd", None)
        dpi = (user.GetDpiForWindow(taskbar) if taskbar else 0) or user.GetDpiForSystem()
        size = user.GetSystemMetricsForDpi(49, dpi)  # SM_CXSMICON
        found = user.LoadImageW(None, str(ASSETS / "icon.ico"), 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
        if not found:
            try:
                picture = (ASSETS / "icon.png").read_bytes()
                found = user.CreateIconFromResourceEx(picture, len(picture), True, 0x30000, size, size, 0)  # it takes a PNG as it is
            except OSError:
                pass
        return found or user.LoadIconW(None, 32512)  # IDI_APPLICATION: a plain one is better than none

    def _renew(self):
        old, self.picture = self.picture, self._load()
        self._apply()
        if old:
            self.user.DestroyIcon(old)  # the shell has its own copy

    def _data(self):
        return Data(cbSize=ctypes.sizeof(Data), hWnd=self.window, uID=1, uFlags=FLAGS, uCallbackMessage=CLICKED, hIcon=self.picture,
                    szTip=self.tray.tooltip()[:127])

    def _apply(self):
        """Add, change or remove the icon, as the tray says."""
        self.user.KillTimer(self.window, 1)
        if not self.tray.visible:
            self._remove()
            return
        data, notify = self._data(), self.shell.Shell_NotifyIconW
        if self.added and notify(MODIFY, data):
            return
        notify(DELETE, data)  # one that is there after all would keep ADD from working
        self.added = bool(notify(ADD, data))
        if self.added:
            data.uVersion = 4  # NOTIFYICON_VERSION_4: the clicks and the place for the menu as they are now
            notify(SETVERSION, data)
        else:
            if not self.said:
                logging.info("The notification area does not take the icon yet. Trying again")
                self.said = True
            self.user.SetTimer(self.window, 1, RETRY, None)

    def _remove(self):
        if self.added:
            self.shell.Shell_NotifyIconW(DELETE, self._data())
            self.added = False

    def _build(self, items, commands):
        """A menu of Windows for these lines. `commands` gets {its number in the menu: command}."""
        user, menu = self.user, self.user.CreatePopupMenu()
        for item in items:
            label = item.label.replace("&", "&&")  # a single one would underline the next letter
            if not item.label:
                user.AppendMenuW(menu, 0x800, 0, None)  # MF_SEPARATOR
            elif item.items:
                user.AppendMenuW(menu, 0x10, self._build(item.items, commands), label)  # MF_POPUP
            else:
                number = len(commands) + 1
                commands[number] = item.command
                user.AppendMenuW(menu, 0, number, label)
                if item.checked:
                    user.CheckMenuRadioItem(menu, number, number, number, 0)
                if item.default:
                    user.SetMenuDefaultItem(menu, number, 0)
        return menu

    def _menu(self, x, y):
        user, commands = self.user, {}
        menu = self._build(self.tray.menu(), commands)
        try:
            user.SetForegroundWindow(self.window)  # else a click elsewhere does not close the menu
            # TPM_RETURNCMD, TPM_NONOTIFY, TPM_RIGHTBUTTON, and TPM_RIGHTALIGN where the user's menus open to the left
            picked = user.TrackPopupMenuEx(menu, 0x100 | 0x80 | 0x2 | (0x8 if user.GetSystemMetrics(40) else 0), x, y, self.window, None)
            user.PostMessageW(self.window, NULL, 0, 0)  # as Windows asks for after such a menu
        finally:
            user.DestroyMenu(menu)  # with those inside it
        if picked in commands:
            self._select(commands[picked])
