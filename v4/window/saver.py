"""The picture of a screen saver on the monitors, a process of its own that is there only as long as it plays: `v4lighting.py --saver [name]`.

It decides where the pictures stand, the seed and the moment at which the world begins, and says that in shared memory for the service, see service/saving.py. Each monitor is a window into the same
world at its true place, drawn by the graphics card at the monitor's own rate.

It ends at once and softly: any key, a click, the wheel, a touch, or the mouse moved by more than MOVED within a second. The key goes to this window and nowhere else, and the window stays, already
unseen, until the key is let go: else its repeats would land in whatever is below. It also ends when another window comes to the front, such as a call.

It is not a lock. It never asks for the keyboard alone (an X grab), as another program that wants it, such as the system's lock, could then not have it. When the system locks or puts the
screen off, the pictures go, and the lights go on alone, or end if the user wants that.

How others do it: xscreensaver ignores motion of up to 10 pixels in a second ("pointerHysteresis" in its manual, "man xscreensaver"), has one window for each monitor and does not support Wayland.
Those of Windows end on any key, click or WM_MOUSEMOVE, and when another window comes to the front (Microsoft, "Handling Screen Savers"), and do not start when a program blocks SC_SCREENSAVE.
"""
import math
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QAbstractNativeEventFilter, QEvent, Qt, QTimer, QUrl, QVariantAnimation
from PySide6.QtGui import QColor, QCursor, QVector4D
from PySide6.QtQuick import QQuickView, QSGRendererInterface

from ..core import ipc, savers, scene
from ..core.store import Store
from ..system import awake, screen
from .showing import Showing

HERE = Path(__file__).parent
COMES, GOES = 1.2, .28      # seconds in which the picture comes over the desktop and goes
MOVED = 12                  # pixels within a second that are no jitter
GRACE = .5                  # seconds at the beginning in which the mouse may still move: the hand that started it leaves it
FRONT = 2.                  # seconds in which the window has to be in front, else keys would go elsewhere, and it ends
HOLDS = 1.5                 # seconds that it waits for a key to be let go
TELLS, LOOKS = 500, 1000    # milliseconds between two words to the service, and between two looks at the screen
PANEL = .008                # seconds until a monitor shows what it got, about: its pixels and half of a picture
SLOW, FINER = 1.7, (1., .6, .4)  # so many times too long for a picture, and all is drawn coarser by these steps
GENTLE = 1.6                # seconds that the world has to answer a touch, if the user wants that


def monitors(screens):
    """[what ambient.placed() wants of each screen], from left to right as system/screen.py has them, and the screens in this order."""
    screens = sorted(screens, key=lambda s: (s.geometry().x(), s.geometry().y()))
    return [SimpleNamespace(width=s.geometry().width(), height=s.geometry().height(), wide=s.physicalSize().width(), high=s.physicalSize().height()) for s in screens], screens


def lights():
    """The devices that the service has, as scene.Device."""
    try:
        return [scene.device_from(one) for one in ipc.Live("scene").read()["devices"]]
    except (TypeError, KeyError, ValueError):
        return []


class Window(QQuickView):
    """One monitor."""
    def __init__(self, screen_, showing, rect, host):
        super().__init__()
        self.host = host
        self.setFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Window)
        self.setTitle("V4 Lighting screen saver")
        self.setColor(QColor("black"))
        self.setCursor(QCursor(Qt.BlankCursor))
        self.setScreen(screen_)
        self.setGeometry(screen_.geometry())
        self.setResizeMode(QQuickView.SizeRootObjectToView)
        if rect:
            self.setInitialProperties({"world": showing, "rect": QVector4D(*rect)})
            self.setSource(QUrl.fromLocalFile(str(HERE / "qml/SaverPicture.qml")))
        self.setOpacity(0.)

    def event(self, e):
        return self.host.noticed(self, e) or super().event(e)


class Display(QAbstractNativeEventFilter):
    """Windows tells a window that asked for it when the screen goes off and on: WM_POWERBROADCAST with GUID_CONSOLE_DISPLAY_STATE."""
    GUID = bytes.fromhex("5695e66f4a70a0478f24c28d936fda47")     # {6fe69556-704a-47a0-8f24-c28d936fda47}

    def __init__(self, window):
        super().__init__()
        import ctypes
        from ctypes import wintypes
        self.off, self.ctypes, self.message = False, ctypes, wintypes.MSG
        ask = ctypes.windll.user32.RegisterPowerSettingNotification
        ask.argtypes, ask.restype = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint], ctypes.c_void_p
        self.asked = ask(int(window.winId()), self.GUID, 0)

    def nativeEventFilter(self, kind, message):
        said = self.message.from_address(int(message))
        if said.message == 0x218 and said.wParam == 0x8013 and said.lParam:
            setting = self.ctypes.string_at(said.lParam, 21)            # the GUID, a length, and 0 for off
            if setting[:16] == self.GUID:
                self.off = setting[20] == 0
        return False, 0


class Playing:
    def __init__(self, app, name="", why="", data=None, seed=None, hand=None):
        self.app, self.data = app, data or Store().data
        self.said, _ = savers.clean(self.data.get("saver"))
        self.live = ipc.Live("saver")
        shown = savers.show(name or self.said["saver"], self.data, seed)
        shown = {**shown, **savers.today(shown["name"], plays=True), **({"hand": hand} if hand else {})}
        found, screens = monitors(app.screens())
        self.stage = savers.stage_.of(self.data, lights(), found)
        rate = max((s.refreshRate() for s in screens), default=60.) or 60.
        self.began = time.monotonic() + .4
        self.showing = Showing(shown, self.stage, self.began, 1.5 / rate + PANEL)
        self.shown, self.why = {**shown, "began": self.began, "late": self.said["late"]}, why
        self.pictures, self.ending, self.down, self.ended = True, None, set(), False
        self.wave, self.service, self.served = None, ipc.Live(), False
        self.fine, self.frames, self.expects = 0, [], 1 / rate
        self.moves, self.front = [], False
        main = self.stage.screens[0][5] if self.stage.screens else 0
        rects = {n: (x - wide / 2, z, wide, high) for x, _, z, wide, high, n in self.stage.screens}
        every = self.said["screens"] == "all"
        self.windows = [Window(s, self.showing, rects.get(n) if every or n == main else None, self) for n, s in enumerate(screens)]
        self.main = self.windows[min(main, len(self.windows) - 1)]
        self.main.afterAnimating.connect(self.tick)
        self.main.frameSwapped.connect(self.swapped)
        self.lock = screen.Lock()
        self.lock.__enter__()
        self.display = Display(self.main) if ipc.WINDOWS else None
        if self.display:
            app.installNativeEventFilter(self.display)
        app.screenAdded.connect(lambda _: self.leave("another monitor came")), app.screenRemoved.connect(lambda _: self.leave("a monitor went"))
        self.telling, self.looking = QTimer(interval=TELLS), QTimer(interval=LOOKS)
        self.telling.timeout.connect(self.tell), self.looking.timeout.connect(self.look)
        self.fade = QVariantAnimation(startValue=0., endValue=1., duration=round(COMES * 1000))
        self.fade.valueChanged.connect(self.faded)

    def start(self):
        for window in self.windows:
            window.showFullScreen()
        self.main.raise_(), self.main.requestActivate()
        self.pointer = QCursor.pos()
        self.tell(), self.telling.start(), self.looking.start(), self.fade.start()
        QTimer.singleShot(round(FRONT * 1000), lambda: self.front or self.leave("it did not come to the front"))

    def tell(self):
        """What the service plays on the lights. The stamp first, so that it sees at once that there is news."""
        stage = self.stage if self.pictures else self.stage.without(savers.stage_.PICTURE)
        self.live.publish({"stamp": time.monotonic(), "saver": {**self.shown, "stage": stage.said(), **({"wave": self.wave} if self.wave else {})}})

    def tick(self):
        if self.pictures:
            self.showing.tick()

    def swapped(self):
        """Draw coarser where the graphics card can't keep up: what the eye sees first is that a motion stops."""
        now = time.perf_counter()
        self.frames.append(now)
        if now - self.frames[0] < 2.5 or len(self.frames) < 6:
            return
        early = sum(at - self.frames[0] < .5 for at in self.frames)     # the first ones build what they need
        each, self.frames = (now - self.frames[early]) / max(1, len(self.frames) - 1 - early), []
        if each > max(SLOW * self.expects, .022) and self.fine < len(FINER) - 1:
            self.fine += 1
            for window in self.windows:
                if window.rootObject():
                    window.rootObject().setProperty("fine", FINER[self.fine])

    def faded(self, value):
        for window in self.windows:
            window.setOpacity(value)

    def look(self):
        """Whether the screen is locked or off."""
        if self.ending:
            return
        frame = self.service.read() or {}
        if frame.get("stamp") == 0 and self.served:
            return self.leave("the service ended")
        self.served = self.served or time.monotonic() - frame.get("stamp", 0) < 2
        gone = self.lock.on or (self.display.off if self.display else awake.dark())
        if gone and self.pictures:
            if not self.said["after"]:
                return self.leave("the screen went off")
            self.pictures = False
            for window in self.windows:
                window.hide()
            self.tell()
        elif not gone and not self.pictures:
            self.leave("somebody is back")

    # What ends it

    def noticed(self, window, e):
        """Whether an event of a window is for nobody else."""
        kind = e.type()
        if kind == QEvent.KeyPress:
            if e.nativeScanCode() in self.down or not e.isAutoRepeat() and (self.why == "idle" or time.monotonic() > self.began + GRACE):
                self.down.add(e.nativeScanCode())
                self.answer("a key")    # not the keys of the shortcut that started it, which are still down
        elif kind == QEvent.KeyRelease:
            if not e.isAutoRepeat():
                self.down.discard(e.nativeScanCode())
        elif kind in (QEvent.MouseButtonPress, QEvent.Wheel, QEvent.TouchBegin, QEvent.TabletPress):
            self.answer("a click")
        elif kind == QEvent.MouseMove:
            self.moved(e.globalPosition())
        elif kind == QEvent.FocusIn:
            self.front = True
        elif kind == QEvent.FocusOut and self.front:
            QTimer.singleShot(400, self.behind)
        elif kind == QEvent.Close:
            self.leave("it was closed")
        else:
            return False
        return kind not in (QEvent.FocusIn, QEvent.FocusOut)

    def moved(self, at, now=None):
        """The mouse trembles when somebody walks by. Only what goes farther than that within a second counts."""
        now = time.monotonic() if now is None else now
        self.moves = [(when, x, y) for when, x, y in self.moves if now - when < 1] + [(now, at.x(), at.y())]
        if now > self.began + GRACE and math.dist(self.moves[0][1:], self.moves[-1][1:]) > MOVED:
            self.answer("the mouse")

    def behind(self):
        if self.pictures and not self.ending and not self.lock.on and not any(window.isActive() for window in self.windows):
            self.leave("another window came to the front")

    def answer(self, what):
        """Somebody is there. If the user wants it soft, a wave of light goes out from there through the whole place first."""
        if self.said["softly"] and not self.wave and not self.ending:
            x, y, z, wide, high, _ = self.stage.screen
            self.wave = [x, y, z, time.monotonic() - self.began]
            self.showing.wave(self.wave)
            self.tell()
            QTimer.singleShot(round(GENTLE * 1000), lambda: self.leave(what))
        elif not self.wave or time.monotonic() - self.began > self.wave[3] + .4:   # the second time it ends at once
            self.leave(what)

    def leave(self, why):
        if self.ending:
            return
        self.ending = why
        self.telling.stop()
        self.live.publish({"stamp": 0, "saver": None})       # the lights begin to go back now, as the picture does
        self.fade.stop()
        now = self.windows[0].opacity()
        self.fade = QVariantAnimation(startValue=now, endValue=0., duration=round(GOES * 1000))
        self.fade.valueChanged.connect(self.faded)
        self.fade.finished.connect(self.close)
        self.fade.start()
        self.until = time.monotonic() + HOLDS

    def close(self):
        if self.down and time.monotonic() < self.until:
            QTimer.singleShot(20, self.close)
            return
        self.ended = True
        for window in self.windows:
            window.hide()       # now, not when the process has cleaned up behind itself
        self.lock.__exit__()
        self.app.quit()


def run(name="", why=""):
    lock = ipc.single_instance("Saver")
    if not lock:
        return
    from .app import application
    app = application()
    try:
        hand = [float(v) for v in os.environ.get("V4_HAND", "").split(",")]
    except ValueError:
        hand = None
    playing = Playing(app, name, why, hand=hand if hand and len(hand) == 2 else None)
    if playing.main.rendererInterface().graphicsApi() == QSGRendererInterface.Software:
        sys.exit("The screen saver needs a graphics card that Qt can use.")
    ipc.start_service()
    playing.start()
    app.exec()
    for window in playing.windows:
        window.setSource(QUrl())
