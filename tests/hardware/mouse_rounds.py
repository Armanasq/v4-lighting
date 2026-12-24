#!/usr/bin/env python3
"""How long does the MSI M99 Pro take for one round of its effect "neon", and where in it is it now? The owner taps along.

    python3 tests/hardware/mouse_rounds.py          a small window opens. About 23 rounds of the mouse
    python3 tests/hardware/mouse_rounds.py          again later, at the time it says: 6 rounds, which make it far more exact
    python3 tests/hardware/mouse_rounds.py new      forgets the taps and starts again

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
import statistics
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.core import ipc  # noqa: E402
from v4.devices.backends import msi_mouse  # noqa: E402
from v4.system import setup  # noqa: E402

FIRST, AGAIN = (("red", 10), ("green", 5), ("blue", 5), ("red", 3)), (("red", 6),)
SEEN, LEAST = 1 / 20, .03  # of a round: a difference that can be seen; seconds: nobody taps better than this, whatever a few taps say
NOTES = ipc.RUNTIME / "mouse-rounds.json"


class Unclear(Exception):
    pass


class Fit:
    """What the taps say. `groups`: [(color, [seconds, ...])] in the order of time, the first of them red."""
    def __init__(self, groups):
        self.rows, self.round, self.places, self.dropped = [], None, {}, 0  # rows: (color, number of the round, time)
        for color, times in groups:
            self._add(color, times)

    def _add(self, color, times):
        if self.round is None:
            gaps = np.diff(times)
            if len(gaps) < 3:
                raise Unclear("too few taps")
            gaps = [gap for gap in gaps if gap > .4 * statistics.median(gaps)]  # without double presses
            self.round = statistics.median(gap for gap in gaps if gap < 1.5 * min(gaps))  # and without missed rounds
        elif color in self.places and self.error(times[0]) > self.round / 6:
            raise Unclear("the last time is too long ago to know how many rounds have passed. Start again with \"new\"")
        number, last, start = round((times[0] - self.places.get(color, times[0])) / self.round), times[0], len(self.rows)
        for at in times:
            steps = round((at - last) / self.round)  # from the press before, where the error of the round is smallest
            if at == times[0] or steps:
                number, last = number + steps, at
                self.rows.append((color, number, at))
        self.dropped += len(times) - (len(self.rows) - start)
        self._solve()
        far = [row for row in self.rows[start:] if abs(row[2] - self.places[color] - row[1] * self.round) > self.round / 6]
        if len(far) > len(times) / 5:
            raise Unclear("the taps do not fit an even round")
        if far:
            self.rows, self.dropped = [row for row in self.rows if row not in far], self.dropped + len(far)
            self._solve()

    def _solve(self):
        colors = sorted({row[0] for row in self.rows})
        self.zero = self.rows[0][2]
        matrix = np.array([[number, *(color == other for other in colors)] for color, number, _ in self.rows], float)
        times = np.array([at - self.zero for *_, at in self.rows])
        found = np.linalg.lstsq(matrix, times, rcond=None)[0]
        self.round, self.places = float(found[0]), {color: self.zero + float(place) for color, place in zip(colors, found[1:])}
        spare = len(times) - len(found)
        self.scatter = max(LEAST, float(np.sqrt(((times - matrix @ found) ** 2).sum() / spare))) if spare > 1 else .1
        self.spread, self.red = np.linalg.pinv(matrix.T @ matrix) * self.scatter ** 2, 1 + colors.index("red")

    def error(self, at):
        """How far off the forecast for red may be at this time, in seconds (one standard deviation)."""
        row = np.zeros(len(self.spread))
        row[0], row[self.red] = (at - self.places["red"]) / self.round, 1
        return float(np.sqrt(row @ self.spread @ row))

    def lasts(self, share):
        """Seconds after the last tap until the error is this share of a round."""
        last, step = self.rows[-1][2], 0.
        for power in range(24, -1, -1):
            if self.error(last + step + 2 ** power) < share * self.round:
                step += 2 ** power
        return step

    def share(self, color):
        """Where in the round, from red, this color comes: 0 to 1."""
        return (self.places[color] - self.places["red"]) / self.round % 1


def told(seconds):
    return f"{seconds:.0f} s" if seconds < 120 else f"{seconds / 60:.0f} minutes" if seconds < 7200 else f"{seconds / 3600:.1f} hours"


def report(fit):
    lines = [f"One round takes {fit.round:.4f} s, give or take {fit.spread[0, 0] ** .5 * 1000:.1f} ms",
             f"{len(fit.rows)} taps used, {fit.dropped} left out. They scatter by {fit.scatter * 1000:.0f} ms"]
    if {"green", "blue"} <= set(fit.places):
        green, blue = fit.share("green"), fit.share("blue")
        lines.append(f"Order: red, {'green, blue' if green < blue else 'blue, green'}. Green comes after {green:.3f} of a round, blue after {blue:.3f}. "
                     f"Even would be {'0.333 and 0.667' if green < blue else '0.667 and 0.333'}, give or take {fit.scatter / 2 / fit.round:.3f}")
    lines.append(f"Lights that follow this would be apart by 1/20 of a round after about {told(fit.lasts(SEEN))}")
    lines.append(f"To make it more exact, run this again in {told(max(60, min(fit.lasts(SEEN), 86400)))}, at the latest in {told(fit.lasts(1 / 8))}")
    return lines


def plugged():
    """(when the mouse got power, on time.monotonic(), and its number since then), or None."""
    mice = setup.mice()
    if len(mice) != 1:
        return None
    return time.monotonic() - int((mice[0][0] / "power/connected_duration").read_text()) / 1000, mice[0][1]


def begin(new):
    """(what is kept from before, the colors to tap), or OSError or Unclear."""
    power = plugged()
    said = msi_mouse.ask("read")[1]
    if not power or not said["effect"].startswith("03"):
        raise Unclear(f"the mouse is not in its effect neon (it says {said['effect']}). Choose a profile with a rainbow that all lights go through together")
    try:
        notes = json.loads(NOTES.read_text())
    except (OSError, ValueError):
        notes = {}
    # Another number, time of plugging in, or effect: its round has started anew. A restarted computer has a new clock too.
    if new or notes.get("number") != power[1] or abs(notes["power"] - power[0]) > 2 or notes["effect"] != said["effect"]:
        notes = {"number": power[1], "power": power[0], "effect": said["effect"], "groups": []}
    return notes, AGAIN if notes["groups"] else FIRST


class Taps:
    """Goes through the colors. tap() with the time of each press; `done` at the end."""
    def __init__(self, notes, colors):
        self.notes, self.colors, self.groups, self.done, self.result = notes, colors, [[colors[0][0], []]], False, []
        self.last = -1e9

    @property
    def asks(self):
        return self.colors[len(self.groups) - 1]

    def tap(self, at):
        times = self.groups[-1][1]
        if self.done or at - self.last < .25:
            return
        self.last = at
        times.append(at)
        if len(times) == self.asks[1]:
            self.done = len(self.groups) == len(self.colors)
            self.keep()
            if not self.done:
                self.groups.append([self.colors[len(self.groups)][0], []])

    def keep(self):
        """After every color, so that closing the window early loses no more than the last one."""
        groups = self.notes["groups"] + self.groups
        try:
            fit = Fit(groups)
        except Unclear as error:
            self.result = [f"Not clear: {error}"]
            return
        red = fit.places["red"]
        self.result = report(fit)
        self.result.append(f"Red was {(red - self.notes['power']) % fit.round:.2f} s into a round counted from plugging in")
        NOTES.parent.mkdir(mode=0o700, exist_ok=True)
        ipc.write(NOTES, json.dumps({**self.notes, "groups": groups, "round": fit.round, "red": red}))


def window(taps, clock=time.monotonic):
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
            taps.tap(clock())
            self.show_step()
            if not taps.done:  # to be seen from the corner of the eye, as the eyes are on the mouse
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
            color, count = taps.asks
            have = len(taps.groups[-1][1])
            first = "Look at the mouse, not at this window." if self.isActiveWindow() else "CLICK INTO THIS WINDOW FIRST: your keys go to another program."
            self.text.setText(f"{first}\n\nEach time the mouse is at its most {color}, press any key, or this button. It flashes white when it has counted.\n\n"
                              f"Step {len(taps.groups)} of {len(taps.colors)}: {color}, {have} of {count}. Missed one? Just go on.")
            self.button.setText(f"{color.upper()} now\n{have} of {count}")
            ink = {"red": "#ff3030", "green": "#20d040", "blue": "#5080ff"}[color]
            self.button.setStyleSheet(f"background:{ink};color:#08090b")
    return Window()


def main():
    try:
        taps = Taps(*begin("new" in sys.argv[1:]))
    except (OSError, Unclear) as error:
        print(f"Not possible: {error}")
        return 1
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    shown = window(taps)
    shown.show()
    shown.raise_()
    shown.activateWindow()
    app.exec()
    print("\n".join(taps.result) or "Closed before the end. Nothing was kept")
    return 0 if taps.result and not taps.result[0].startswith("Not clear") else 1


if __name__ == "__main__":
    sys.exit(main())
