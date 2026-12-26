"""Opens the window and keeps it running."""
import gc
import os
import sys
import time
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon, QSurfaceFormat
from PySide6.QtQuick import QQuickView

from ..core import ipc, settings
from .adding import Adding
from .bridge import Bridge
from .calibrating import Calibrating
from .desk import Desk
from .nodes import Nodes
from .pictures import Pictures
from .profiles import Profiles
from .regions import Regions
from .volumes import Volumes
from .room import Room
from .settings import Settings
from .simulate import Simulation
from .studio import Studio
from .testing import Testing

HERE = Path(__file__).parent
FAMILY = "Barlow Semi Condensed"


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


def window(store=None):
    """The window and its bridge. Call `bridge.tick()` about 30 times a second."""
    pictures = Pictures(HERE / "icons")
    bridge = Bridge(pictures, FAMILY, store)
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
    context.setContextProperty("A", Adding(bridge))
    context.setContextProperty("N", nodes)
    context.setContextProperty("E", Testing(bridge, view))
    context.setContextProperty("family", FAMILY)
    view.setResizeMode(QQuickView.SizeRootObjectToView)
    view.setTitle("V4 Lighting")
    view.setMinimumSize(view.size().__class__(820, 520))
    screen = QGuiApplication.primaryScreen().availableGeometry()
    view.resize(min(1440, screen.width()), min(900, screen.height() - 40))  # 40: the title bar
    view.setSource(QUrl.fromLocalFile(str(HERE / "qml/Main.qml")))
    if view.status() != QQuickView.Ready:
        raise RuntimeError("\n".join(error.toString() for error in view.errors()))
    return view, bridge


def take_over(mine):
    """The lock of the one window, or None if a window with the same code is there, which is raised instead. A window of other code,
    as after an update, is asked to close: the one that was just opened is the one the user means."""
    lock = ipc.single_instance("Window")
    if lock:
        return lock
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
    app = application()
    view, bridge = window()
    ipc.start_service()  # also if one runs: it may be of another version
    bridge.waited = time.monotonic()
    gc.collect(), gc.freeze()  # else the collector goes through all of this again and stops a drag for 8 to 20 ms every second

    def tick():
        bridge.tick()
        asked = ipc.collect("raise")  # the code of the window that was opened just now
        if bridge.closing or asked and asked != mine:
            app.quit()
        elif asked is not None:
            view.show()
            view.raise_()
            view.requestActivate()
    clock = QTimer(interval=33)
    clock.timeout.connect(tick)
    clock.start()
    tick()
    view.show()
    app.exec()
    view.setSource(QUrl())  # before the bridge goes, which every page uses
