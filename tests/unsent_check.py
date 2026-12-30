#!/usr/bin/env python3
"""The Color Nobody Sent (v4/engine/unsent.py): what the lamps send in that minute, and what a textbook model of the eye makes of it. And its page in the window. About 40 seconds.

    python3 tests/unsent_check.py          V4_SHOTS=/some/folder also saves screenshots of the page

Whether people see the green light can only be found out with people: ten look at the dot, and if fewer than seven say something green ran round the screen, the effect is dead. That was
not done. What is checked here is that nothing the lamps send gives the green away, and that a model that knows nothing of this app foresees it.

Pass criteria, written before the first run. The known answers:
  smoke    the app's Player, the engine and the driver's own fitting: 30 s after "begin" the left half of ring and wall is violet (red and blue over 5 times the green), the right half gray,
           and each strip gets at most 13 areas in every picture
  waits    until it is begun, and after its 60 s, only the ring glows, below a tenth, and the picture stands still so that the service rests. Keys do not begin it. Asked to end, it ends at once
  honest   for the first 47 s no light of the strips is sent more green than red. That is before the green comes
  equal    the gap and the violet are as bright: .30, .55 and .15 of red, green and blue light (WS2812B), within 5 %. With the setting at 1.2 the gap is a fifth brighter
  round    at each place of the ring the gap comes once in 1.3 s: 20 s / 1.3 = 15 times, one more or less
  flashes  no light goes brighter and darker by a tenth more than 3 times a second (WCAG 2.2, 2.3.1), and none turns to and from red more than 3 times a second
  model    von Kries: each kind of cone is worth less by what it was given before. After violet (left) and gray (right), both of the same brightness, with cones of Hunt, Pointer and Estevez
           and the LEDs' places (.69, .31), (.17, .71) and (.13, .07) in the CIE diagram, at half of the full effect: the gray gap looks green or yellow-green (nearer to green than the gray itself
           is, by .05 or more in y), and the green of the left half lies outside the triangle of all colors that the lamps can mix, that of the right half on its corner
  supply   never more than 4 A for a strip of 12 V, 10 W a metre and 4.35 m
  page     the button of the effect opens the page. Its sentences are there before and after, all its buttons have names, it asks the service to begin, Escape ends it and asks to end
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"unsent-{os.getpid()}")
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QT_QPA_PLATFORM="offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

import numpy as np  # noqa: E402

sys.path[:0] = [str(Path(__file__).resolve().parent / "support")]
import chair  # noqa: E402
from chair import DESK, RING  # noqa: E402

from v4.core import ipc, scene  # noqa: E402
from v4.devices import power  # noqa: E402

BRIGHT, bad = np.array((.30, .55, .15)), []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


def play(**settings):
    return chair.Play([{"pattern": "unsent", **settings}], press=[(1 + i / 5, (3, 3)) for i in range(5)])


def show(one):
    return next(one for engine in one.player.engines.values() for _, one in engine._made.values())


def runs(colors):
    return 1 + sum(a != b for a, b in zip(colors, colors[1:]))


begin = {"pattern": "unsent", "begin": True}
one, fed = play(), power.Supply({"volts": 12, "amps": 5, "watts": 10, "length": 4350, "plug": False}, 87, 1)
before = [one.lights(2 + i / 10) and dict(one.frames) for i in range(20)]
quiet = all(f == before[0] for f in before) and not any(before[0][DESK]) and not any(before[0][scene.BLACKWIDOW_V4.id]) and max(chair.LIGHT[list(before[0][RING])]) < .1
one.player.ask(begin)
start, rate, light, sent, most, drawn = 4.1, 30, [], [], 0, 0.
for i in range(62 * rate):
    now = one.lights(start + i / rate)
    light.append(np.vstack([now[DESK], now[RING]]))
    sent.append(np.vstack([one.sent[DESK], one.sent[RING]]))
    most, drawn = max(most, *(runs(v) for v in one.sent.values())), max(drawn, fed.draws(one.frames[DESK]))
light, sent, stage = np.array(light), np.array(sent), show(one)
ring = np.arange(87, 87 + 112)
x = np.r_[stage.x if hasattr(stage, "x") else stage.stage.spots[:, 0]]
kinds = np.array(stage.stage.ids)
x = np.r_[x[kinds == DESK], x[kinds == RING]]
at = light[int(33 * rate)]
left, right = at[x < -150].mean(axis=0), at[(x > 150)].mean(axis=0)
check("smoke", min(left[0], left[2]) > 5 * left[1] and .8 < right[1] / right[0] <= 1.01 and most <= 13, f"left {left.round(2)}, right {right.round(2)}, at most {most} areas")
after = [one.lights(start + 63 + i / 10) and dict(one.frames) for i in range(20)]
other = play()
other.lights(1.)
other.player.ask(begin)
other.lights(20.)
running = max(other.frames[RING])
other.player.ask({"pattern": "unsent", "begin": False})
other.lights(20.1)
ended = max(chair.LIGHT[list(other.frames[RING])])
check("waits", quiet and all(f == before[0] for f in after) and running > 200 and ended < .1, f"still before: {quiet}, as before when it is over: {after[-1] == before[0]}, asked to end: {ended:.2f}")

upto = int(46.8 * rate)   # what is seen at 47 s is sent a tenth earlier
check("honest", (sent[:upto, :, 1] <= sent[:upto, :, 0]).all() and sent[int(52 * rate), :, 1].min() > 180, f"most green over red before: {int((sent[:upto, :, 1].astype(int) - sent[:upto, :, 0]).max())}")


def gap(balance):
    one = play(balance=balance)
    one.lights(.5)
    one.player.ask(begin)
    one.lights(12.)
    found = one.lights(12.3)[RING]
    grays = found[(found[:, 1] > .1).nonzero()[0]]
    grays = grays[grays[:, 1] >= grays[:, 1].max() - .01].mean(axis=0) @ BRIGHT
    return grays / (found[found[:, 1] < .03].mean(axis=0) @ BRIGHT)


one_, more = gap(1.), gap(1.2)
check("equal", abs(one_ - 1) < .05 and abs(more - 1.2) < .06, f"the gap is {one_:.3f} times as bright as the violet, and {more:.3f} times with the setting at 1.2")
gray = light[6 * rate:26 * rate, 87 + 20][:, 1] > .15
times = int((gray[1:] & ~gray[:-1]).sum())
check("round", abs(times - 15) <= 1, f"{times} times in 20 s")
share = chair.flashes(light[:, :, :] @ BRIGHT, rate)
red = light[..., 0] / np.maximum(light.sum(axis=2), .02)
reds = chair.flashes(np.clip(red, 0, .79), rate)
check("flashes", share == 0 and reds == 0, f"{share:.0%} of the lights in brightness, {reds:.0%} in the share of red")
check("supply", drawn <= 4000, f"at most {drawn:.0f} mA of 4000")

# The eye, from Hunt's and Fairchild's textbooks
PLACES = np.array(((.69, .31), (.17, .71), (.13, .07)))
xyz = np.stack([PLACES[:, 0], PLACES[:, 1], 1 - PLACES.sum(axis=1)]) / PLACES[:, 1] * BRIGHT
cones = np.array(((.4002, .7076, -.0808), (-.2263, 1.1653, .0457), (0, 0, .9182)))
seen = lambda color, tired, usual: np.linalg.solve(cones, (cones @ xyz @ usual / (cones @ xyz @ tired)) ** .5 * (cones @ xyz @ color))  # noqa: E731
place = lambda v: v[:2] / v.sum()  # noqa: E731
violet, neutral, green = light[33 * rate][87 + 60:].max(axis=0) * 0 + left, right, light[int(53 * rate)][x < -150].mean(axis=0)
ghost, plain = place(seen(neutral, violet, neutral)), place(xyz @ neutral)
one_side, other_side = place(seen(green, violet, neutral)), place(seen(green, neutral, neutral))
parts = np.linalg.solve(np.vstack([PLACES.T, np.ones(3)]), np.r_[one_side, 1])   # under 0: outside the triangle
check("model", ghost[1] - plain[1] > .05 and ghost[1] > ghost[0] and parts.min() < -.02 and np.allclose(other_side, PLACES[1], atol=.02),
      f"gap {plain.round(3)} looks {ghost.round(3)}; the left green {one_side.round(3)} is outside by {-parts.min():.2f}, the right one {other_side.round(3)}")

# The page
from dataclasses import asdict  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices
from PySide6 import QtCore, QtGui, QtTest  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.window import app  # noqa: E402

catalog.connected = lambda: []
QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
live, rooms, board = ipc.Live(), ipc.Live("scene"), scene.BLACKWIDOW_V4


def spin(seconds=.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                      "devices": {}, "lights": {board.id: {"name": board.name, "state": "Lit", "kind": board.kind}}, "colors": {}})
        rooms.publish({"devices": [asdict(board)]})
        bridge.tick()
        qt.processEvents()
        time.sleep(.02)


def faces(of):
    found, waiting = [], [QtGui.QAccessible.queryAccessibleInterface(of)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                found.append(child)
                waiting.append(child)
    return found


def press(of, name):
    button = next((f for f in faces(of) if f.text(QtGui.QAccessible.Name) == name and f.role() == QtGui.QAccessible.Button), None)
    if button:
        button.actionInterface().doAction("Press")
    spin(.5)
    return bool(button)


def shot(name):
    if os.environ.get("V4_SHOTS"):
        for size in ((1440, 900), (820, 520)):
            page.resize(*size)
            spin(.3)
            page.grabWindow().save(f"{os.environ['V4_SHOTS']}/unsent-{name}-{size[0]}.png")


view.show()
view.resize(1440, 900)
view.rootContext().contextProperty("P").take("The Color Nobody Sent")
bridge.open(board.id)
spin(1.)
opened = press(view, "Begin the minute")
page = next((w for w in qt.topLevelWindows() if w is not view and w.isVisible() and w.title() == "The Color Nobody Sent"), None)
said, names = [], []
if page:
    page.showNormal()
    shot("before")
    said = [f.text(QtGui.QAccessible.Name) for f in faces(page)]
    names = [f.text(QtGui.QAccessible.Name) for f in faces(page) if f.role() == QtGui.QAccessible.Button]
    ipc.collect("wonder")
    press(page, "Begin")
    asked = json.loads(ipc.collect("wonder") or "{}")
    dark = {f.text(QtGui.QAccessible.Name) for f in faces(page)}
    page.setProperty("part", "after")
    shot("after")
    spin(.2)
    told = " ".join(f.text(QtGui.QAccessible.Name) for f in faces(page))
    names += [f.text(QtGui.QAccessible.Name) for f in faces(page) if f.role() == QtGui.QAccessible.Button]
    press(page, "Once more")
    ipc.collect("wonder")
    page.requestActivate()
    spin(.2)
    QtTest.QTest.keyClick(page, QtCore.Qt.Key_Escape)
    spin(.3)
    stopped = json.loads(ipc.collect("wonder") or "{}")
    check("page", opened and any("Look at the dot" in t for t in said) and asked == begin and stopped == {**begin, "begin": False} and "No lamp sent it" in told and all(names) and
          not any("Look at the dot in" in t for t in dark) and not any(w.isVisible() and w is not view for w in qt.topLevelWindows()), f"{len(dark)} things to read in the dark; buttons {names}, asked {asked}, then {stopped}")
else:
    check("page", False, f"no page (button found: {opened})")

print("FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
os._exit(bool(bad))
