#!/usr/bin/env python3
"""All lights keep to the rainbow that the mouse runs by itself. Are they early or late? Say so here, until they change color together.

    python3 tests/hardware/mouse_step.py          a small window with buttons. V4 Lighting must be running, with a look like Synced Rainbow
    python3 tests/hardware/mouse_step.py start    the same, and first the mouse starts its rainbow, if it does not run: this is one change
                                                  of the mouse, or two, and works only while the look is a rainbow
    python3 tests/hardware/mouse_step.py off      the lights go their own pace again;  "on" lets them follow

Left arrow: the lights earlier, right arrow: later, with Shift in large steps. Enter: they are together now. Closing the window keeps it too.
Without "start" nothing is written to the mouse, and it is not asked anything: what it does comes from the service. For when the calibration page is not there.
"""
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]
import mouse_rounds  # noqa: E402
from v4.core import calibration, ipc  # noqa: E402


def begin(start=False):
    """The Session, or ValueError."""
    live, end = ipc.Live(), time.monotonic() + 8
    while True:
        frame = live.read() or {}
        if "follows" not in frame or time.monotonic() - frame["stamp"] > 3:
            raise ValueError("V4 Lighting is not running, or in a version that cannot do this yet")
        found = [(id, light) for id, light in frame["lights"].items() if light.get("clock")]
        mouse = frame["lights"].get(mouse_rounds.setup.MOUSE_ID)
        if found or not start or not mouse or time.monotonic() > end:
            break
        if start is True:
            calibration.rouse(mouse_rounds.setup.MOUSE_ID)
            start = "asked"
        time.sleep(.2)
    if not found:
        raise ValueError(f"The mouse runs no rainbow now ({mouse['state'] if mouse else 'not connected'}). " +
                         ("Its look must be a rainbow, such as Synced Rainbow" if start else 'Choose Synced Rainbow, then run this with "start"'))
    mouse_rounds.take_over(found[0][0], found[0][1]["clock"])
    return calibration.start(f"eye/{found[0][0]}", frame["lights"])


def window(session):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QGridLayout, QLabel, QPushButton, QWidget

    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("The lights and the mouse")
            self.setStyleSheet("QWidget{background:#121419;color:#f3f1ec;font-size:18px} QPushButton{background:#262a33;border-radius:12px;padding:26px}")
            self.setWindowFlag(Qt.WindowStaysOnTopHint)
            self.text, box = QLabel(wordWrap=True), QGridLayout(self)
            box.addWidget(self.text, 0, 0, 1, 4)
            small, large = session.step["steps"]
            self.buttons = []
            for column, (name, ms) in enumerate((("Much earlier", large), ("Earlier", small), ("Later", -small), ("Much later", -large))):
                self.add(box, name, lambda _=False, ms=ms: self.move(ms), 1, column, 1)
            self.add(box, "Together now", self.finish, 2, 0, 4)
            self.resize(720, 380)
            self.timer = QTimer(self, interval=1000)
            self.timer.timeout.connect(session.keep)
            self.timer.start()
            self.show_step()

        def add(self, box, name, press, row, column, wide):
            button = QPushButton(name, focusPolicy=Qt.NoFocus)
            button.clicked.connect(press)
            self.buttons.append(button)
            box.addWidget(button, row, column, 1, wide)

        def move(self, ms):
            if not session.done:
                session.answer(ms)
                self.show_step()

        def finish(self):
            if not session.done:
                session.finish()
                self.timer.stop()
                self.show_step()

        def keyPressEvent(self, event):
            small, large = session.step["steps"]
            step = large if event.modifiers() & Qt.ShiftModifier else small
            if event.key() in (Qt.Key_Left, Qt.Key_Right):
                self.move(step if event.key() == Qt.Key_Left else -step)
            elif event.key() in (Qt.Key_Return, Qt.Key_Enter) and not event.isAutoRepeat():
                self.finish()

        def closeEvent(self, event):
            session.cancel()
            super().closeEvent(event)

        def show_step(self):
            moved = session.step["value"]
            self.text.setText("\n\n".join(["Kept.", *session.result]) if session.done else
                              f"Look at the mouse and at the keyboard next to it.\n\nThe keyboard changes color after the mouse: Earlier. Before the mouse: Later. When they change together: "
                              f"Together now.\n\nMoved so far: {abs(moved)} ms {'earlier' if moved >= 0 else 'later'}")
            for button in self.buttons:
                button.setVisible(not session.done)
    return Window()


def main():
    try:
        session = begin(sys.argv[1:] == ["start"])
        if sys.argv[1:] in (["on"], ["off"]):
            calibration.lead(session.device, sys.argv[1] == "on")
            print("The lights keep to the mouse" if sys.argv[1] == "on" else "The lights go their own pace")
            ipc.leave(calibration.REQUEST, "{}")
            return 0
    except (ValueError, KeyError) as error:
        print(f"Not possible: {error}")
        return 1
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    shown = window(session)
    shown.show()
    shown.raise_()
    shown.activateWindow()
    app.exec()
    session.cancel()
    print("\n".join(session.result) or "Nothing was moved, nothing was kept")
    return 0


if __name__ == "__main__":
    sys.exit(main())
