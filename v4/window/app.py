"""Opens the window and keeps it running."""
import contextlib
import gc
import json
import os
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QRect, Qt, QTimer, QUrl
from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon, QSurfaceFormat
from PySide6.QtQuick import QQuickView

from ..core import ipc, settings
from ..engine import native
from .adding import Adding
from .bridge import Bridge
from .calibrating import Calibrating
from .cooling import Cooling
from .desk import Desk
from .following import Following
from .inside import Inside
from .laying import Laying
from .nodes import Nodes
from .pictures import Pictures
from .profiles import Profiles
from .regions import Regions
from .volumes import Volumes
from .room import Room
from .savers import Savers
from .session import Session
from .settings import Settings
from .simulate import Simulation
from .strips import Strips
from .studio import Studio
from .timing import Timing
from .wonders import Wonders
from .testing import Testing

HERE = Path(__file__).parent
FAMILY = "Barlow Semi Condensed"
SMALLEST = 820, 520  # of the window
UNSEEN = 1.5  # seconds between two turns of a window that nobody sees. A test that runs in it has to be kept every 3, see loop.TRYING
BAR = 32  # about the height of the title bar, above what Qt calls the window


def application():
    # The shaders need OpenGL 3 or later. Windows uses Direct3D whatever is asked for here.
    wanted = QSurfaceFormat()
    wanted.setVersion(3, 3)
    wanted.setProfile(QSurfaceFormat.CoreProfile)
    QSurfaceFormat.setDefaultFormat(wanted)
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication([sys.argv[0]])
    app.setApplicationName("V4 Lighting")
    app.setDesktopFileName("v4-lighting")
    app.setWindowIcon(QIcon(str(settings.FOLDER / "v4/assets/icon.png")))
    for path in (HERE / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(path))
    return app


def window(store=None, code=None):
    """The window and its bridge. `code`: ipc.code(), if it is known already. Call `bridge.tick()` about 30 times a second."""
    pictures = Pictures(HERE / "icons")
    bridge = Bridge(pictures, FAMILY, store, code)
    view, desk = QQuickView(), Desk(bridge)
    room = Room(bridge, desk)
    nodes = Nodes(bridge, desk, room)
    desk.setParent(bridge), room.setParent(bridge), nodes.setParent(bridge)
    view.engine().addImageProvider("v4", pictures)
    context = view.rootContext()
    context.setContextProperty("D", bridge)
    context.setContextProperty("K", desk)
    context.setContextProperty("R", room)
    on_desk, in_room = Regions(bridge, desk), Volumes(bridge, desk, room)
    context.setContextProperty("G", on_desk)
    context.setContextProperty("V", in_room)
    context.setContextProperty("L", Simulation(bridge, on_desk, in_room))
    context.setContextProperty("M", Calibrating(bridge))
    context.setContextProperty("P", Profiles(bridge))
    context.setContextProperty("S", Studio(bridge))
    context.setContextProperty("O", Settings(bridge))
    context.setContextProperty("H", Cooling(bridge))
    context.setContextProperty("F", Following(bridge))
    context.setContextProperty("W", Timing(bridge))
    context.setContextProperty("A", Adding(bridge))
    context.setContextProperty("I", Inside(bridge))
    context.setContextProperty("N", nodes)
    context.setContextProperty("E", Testing(bridge, view))
    context.setContextProperty("J", Laying(bridge, desk, view))
    context.setContextProperty("Y", Strips(bridge, desk))
    context.setContextProperty("Q", Wonders(bridge))
    context.setContextProperty("X", Savers(bridge))
    context.setContextProperty("U", Session(bridge))
    context.setContextProperty("family", FAMILY)
    view.setResizeMode(QQuickView.SizeRootObjectToView)
    view.setTitle("V4 Lighting")
    view.setMinimumSize(view.size().__class__(*SMALLEST))
    screen = QGuiApplication.primaryScreen().availableGeometry()
    view.resize(min(1440, screen.width()), min(900, screen.height() - 40))  # 40: the title bar
    view.setSource(QUrl.fromLocalFile(str(HERE / "qml/Main.qml")))
    if view.status() != QQuickView.Ready:
        raise RuntimeError("\n".join(error.toString() for error in view.errors()))
    return view, bridge


def placed(saved, screens):
    """(x, y, width, height) for a window that was at `saved`, {"x", "y", "width", "height"}, on screens that now have these free areas
    (x, y, width, height); or None where it can't go back: nothing of its title bar would be on a screen, or `saved` makes no sense."""
    try:
        x, y, width, height = (saved[key] for key in ("x", "y", "width", "height"))
    except (KeyError, TypeError):
        return None
    if any(type(value) is not int or abs(value) > 100_000 for value in (x, y, width, height)):
        return None
    width, height = max(SMALLEST[0], width), max(SMALLEST[1], height)
    for left, top, wide, high in screens:
        # enough to take hold of: 120 across, and a bar's height around the top edge. A bar that sticks out above is moved down
        if min(x + width, left + wide) - max(x, left) >= 120 and min(y + BAR, top + high) - max(y - BAR, top) >= BAR:
            return x, max(y, top + BAR), max(SMALLEST[0], min(width, wide)), max(SMALLEST[1], min(height, high - BAR))
    return None


class Place:
    """Where the window was and how large, kept in window.json beside the presets: it says nothing about the lights, so it is no part of them."""
    def __init__(self, view, folder):
        self.view, self.path = view, folder / "window.json"
        try:
            self.saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            self.saved = None
        self.saved = self.saved if isinstance(self.saved, dict) else {}
        self.now = dict(self.saved)

    def show(self):
        """Show the window where it was, or else as it is."""
        found = placed(self.saved, [screen.availableGeometry().getRect() for screen in QGuiApplication.screens()])
        if found:
            self.view.setGeometry(QRect(*found))
        if self.saved.get("maximized") is True:
            self.view.showMaximized()
        else:
            self.view.show()

    def note(self):
        """Called while the window runs, as a maximized one does not say where it would be otherwise."""
        states = self.view.windowStates()
        if states & Qt.WindowMinimized or not self.view.isVisible():
            return
        self.now["maximized"] = bool(states & Qt.WindowMaximized)
        if not states & (Qt.WindowMaximized | Qt.WindowFullScreen):
            self.now.update(zip(("x", "y", "width", "height"), self.view.geometry().getRect()))

    def save(self):
        if self.now != self.saved:
            with contextlib.suppress(OSError):
                settings.write(self.path, json.dumps(self.now))


def beat(view, bridge, last):
    """One turn of the window's clock: (milliseconds until the next, when the bridge last had its turn). `last`: what this said before.
    A window that nobody sees works 45 times less, and only looks as often as before whether it is wanted again."""
    now, seen = time.monotonic(), view.isExposed() and not view.windowStates() & Qt.WindowMinimized
    if seen or now >= last + UNSEEN:
        bridge.tick(seen)
        last = now
    return 33 if seen else 200, last


def front(view):
    """Bring the window before the others, also one that was minimized: the user started the app again."""
    if view.windowStates() & Qt.WindowMinimized:
        view.setWindowStates(view.windowStates() & ~Qt.WindowMinimized)
    view.show()
    view.raise_()
    view.requestActivate()


def take_over(mine):
    """The lock of the one window, or None if a window with the same code is there, which is raised instead. A window of other code,
    as after an update, is asked to close: the one that was just opened is the one the user means."""
    lock = ipc.single_instance("Window")
    if lock:
        return lock
    if ipc.WINDOWS:
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(0xFFFFFFFF)  # else Windows only lets the other window flash in the taskbar
    ipc.leave("raise", mine)
    for turn in range(50):
        time.sleep(.1)
        lock = ipc.single_instance("Window")
        if lock or not (ipc.RUNTIME / "raise").exists() and turn > 20:  # read and not acted upon: it stays
            break
    return lock


def run():
    if ipc.elevated():
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, "Open V4 Lighting normally, not as administrator. It needs no special rights.", "V4 Lighting", 0x30)
        return
    mine = ipc.code()
    lock = take_over(mine)
    if not lock:
        return
    ipc.collect("raise"), ipc.receive("close")  # drop requests left from an earlier run
    threading.Thread(target=native.warm, daemon=True).start()  # after an update it is compiled, which takes seconds: beside what comes next
    app = application()
    view, bridge = window(code=mine)
    ipc.start_service()  # also if one runs: it may be of another version
    bridge.waited = time.monotonic()
    place = Place(view, bridge.store.folder)
    gc.collect(), gc.freeze()  # else the collector goes through all of this again and stops a drag for 8 to 20 ms every second

    last = 0.

    def tick():
        nonlocal last
        pause, last = beat(view, bridge, last)
        if pause != clock.interval():  # setting it begins the wait anew
            clock.setInterval(pause)
        asked = ipc.collect("raise")  # the code of the window that was opened just now
        if bridge.closing or asked and asked != mine:
            app.quit()
        elif asked is not None:
            front(view)
        place.note()
    clock = QTimer(interval=33)
    clock.timeout.connect(tick)
    clock.start()
    view.visibilityChanged.connect(lambda *_: clock.start(0))  # seen again: at once
    bridge.tick()
    place.show()
    app.exec()
    place.save()
    view.setSource(QUrl())  # before the bridge goes, which every page uses
