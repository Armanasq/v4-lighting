#!/usr/bin/env python3
"""How long does the MSI M99 Pro take for one round of its effect "neon", and where in it is it now? The owner taps along.

    python3 tests/hardware/mouse_rounds.py          a small window opens. About 23 rounds of the mouse
    python3 tests/hardware/mouse_rounds.py          again later, at the time it says: 6 rounds, which make it far more exact
    python3 tests/hardware/mouse_rounds.py new      forgets the taps and starts again
    python3 tests/hardware/mouse_rounds.py import FILE    takes over the round and the colors from a copy of the first version's notes

The same as the calibration page of the app, for when the page is not there: the fit, the steps and the file are v4/core/calibration.py.

Nothing is written to the mouse: it is only asked once, with "read" of the installed root program, whether it shows neon. V4 Lighting
can stay open. Don't change the lighting of the mouse and don't unplug it between two times.

He presses the space bar, or the button, each time the mouse is at its reddest: 10 times. Then 5 times at green, 5 at blue and 3
at red again. A round that he misses does no harm, nor does a double press.

The fit is least squares: time = round * number + place of the color, with one place for each color, so a habit of pressing early or
late moves the place and not the round. What to expect, worked out before the first run from the usual formula, for a person whose
presses scatter by s (50 to 100 ms). All lights run on the computer's clock with this round from then on:

    presses                      error of the round       apart by 1/20 of a round after, for s = 100 ms and a round of 5 / 10 / 20 s
    8 at red                     s / 6.5   15 ms          1 / 5 / 20 minutes, too short for daily use
    this, the first time         s / 28    3.6 ms         5 / 20 / 90 minutes
    and 6 more at that time      0.7 / 0.3 / 0.2 ms       25 minutes / 4 hours / a day
    and 6 more at that time      0.1 ms and less          2 hours / a day / weeks, if the mouse's own clock is that steady,
                                                          which nobody knows

These are standard deviations: two in three times it is better than that, and one in three times worse.
(A tenth of a second is s = 100 ms; half of it doubles the times.) The program works these out anew from the real presses.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.core import calibration, ipc  # noqa: E402
from v4.devices.backends import msi_mouse  # noqa: E402
from v4.system import setup  # noqa: E402

NOTES = ipc.RUNTIME / "mouse-rounds.json"  # of the first version of this script, on 24 December 2026


def begin(new, clock=time.monotonic):
    """The Session, or OSError or ValueError."""
    mice = setup.mice()
    if len(mice) != 1:
        raise ValueError("There is no such mouse, or more than one")
    mouse = msi_mouse.Mouse(mice[0], {})  # only asks "read"
    if new:
        calibration.reset("round/" + mouse.device.id)
    elif mouse.clock:
        take_over(mouse.device.id, mouse.clock)
    return calibration.Taps(mouse.device.id, {"kind": "mouse", "clock": mouse.clock}, clock)


def take_over(id, clock):
    """The taps of the first version. If they are of this mouse as it is now they also say where in its round it is, else only the round."""
    try:
        notes = json.loads(NOTES.read_text())
        same = notes["number"] == clock["number"] and abs(notes["power"] - clock["since"]) < 2 and notes["effect"] == clock["effect"]
        took(id, notes, calibration.clock(clock) if same else None)
    except (OSError, ValueError, KeyError, TypeError):
        return
    NOTES.unlink()


def took(id, notes, now=None):
    if notes["groups"] and not calibration.load().get(id, {}).get("runs"):
        calibration.learn(id, now or {"effect": notes["effect"], "since": notes["power"], "number": notes["number"], "disturbed": True}, notes["groups"], [])


def window(taps):
    from PySide6.QtCore import QEvent, Qt, QTimer
    from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("Tap along with the mouse")
            self.setStyleSheet("QWidget{background:#121419;color:#f3f1ec;font-size:18px} QPushButton{font-size:26px;border-radius:14px;padding:44px}")
            self.text, self.button = QLabel(wordWrap=True), QPushButton(focusPolicy=Qt.NoFocus)
            self.text.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.button.pressed.connect(self.tap)
            box = QVBoxLayout(self)
            box.addWidget(self.text)
            box.addWidget(self.button)
            self.resize(720, 460)
            self.setWindowFlag(Qt.WindowStaysOnTopHint)
            self.show_step()

        def tap(self):
            counted = taps.tap()
            self.show_step()
            if counted and not taps.done:  # to be seen from the corner of the eye, as the eyes are on the mouse
                self.button.setStyleSheet("background:#ffffff;color:#08090b")
                QTimer.singleShot(200, self.show_step)

        def keyPressEvent(self, event):
            if not event.isAutoRepeat() and event.key() != Qt.Key_Escape:
                self.tap()

        def changeEvent(self, event):
            super().changeEvent(event)
            if event.type() == QEvent.ActivationChange:
                self.show_step()

        def show_step(self):
            if taps.done:
                self.text.setText("\n\n".join(taps.result))
                self.button.hide()
                return
            step = taps.step
            color, have, count = step["color"], step["have"], step["of"]
            first = "Look at the mouse, not at this window." if self.isActiveWindow() else "CLICK INTO THIS WINDOW FIRST: your keys go to another program."
            self.text.setText(f"{first}\n\nEach time the mouse is at its most {color}, press any key, or this button. It flashes white when it has counted.\n\n"
                              f"Step {step['number']} of {step['count']}: {color}, {have} of {count}. Missed one? Just go on.")
            self.button.setText(f"{color.upper()} now\n{have} of {count}")
            self.button.setStyleSheet(f"background:#{step['ink']:06x};color:#08090b")
    return Window()


def main():
    if sys.argv[1:2] == ["import"]:  # only the file is read, and the mouse is not asked
        took(setup.MOUSE_ID, json.loads(Path(sys.argv[2]).read_text()))
        known = calibration.load()[setup.MOUSE_ID]["constants"]
        print("\n".join(f"{name}: {known[name]['value']:.4f} +- {known[name]['error']:.4f} {known[name]['unit']}" for name in ("round", "green", "blue") if name in known))
        return 0
    try:
        taps = begin("new" in sys.argv[1:])
    except (OSError, ValueError) as error:
        print(f"Not possible: {error}")
        return 1
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    shown = window(taps)
    shown.show()
    shown.raise_()
    shown.activateWindow()
    app.exec()
    print("\n".join(taps.result) or "Closed before the first color was finished. Nothing was kept")
    return 0 if taps.good else 1


if __name__ == "__main__":
    sys.exit(main())
