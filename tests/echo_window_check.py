#!/usr/bin/env python3
"""The settings of What the Music Leaves and The Sealed Letter in the real window, off screen, pressed through what a screen reader is given. No service, no device. About 20 seconds.

    python3 tests/echo_window_check.py            V4_SHOTS=<folder> saves pictures at 1440 x 900 and 820 x 520

Pass criteria.
quiet     no warning of QML while all of this is done
found     the three effects are in the group Wonders of the list and in no other
songs     with no song kept there is no word of songs. With three: three buttons, the latest first, each saying where it was loudest: at the end, in the middle, at the beginning. Pressing the first
          asks the lights for song 2. Forget: the buttons go and the file holds none
letter    sealed: that it is, its day and the days left are said, and none of the six answers. Its code, which looks like a fault, is said in one sentence after a press on "How can I be sure
          that it was not changed?" and nowhere before, and once it is open with what it was made from. Set to 3: it opens in 3 days, in the file too. Tell me now: six answers and "I don't know". One that
          is wrong: the truth, the guess, and 3 of 4 calls as too few to tell. A new letter: the old one is gone
other     another effect has none of this
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/support")]
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"echo-window-{os.getpid()}")
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QT_QPA_PLATFORM="offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

from dataclasses import asdict  # noqa: E402

from v4.core import ipc, keepsakes, scene  # noqa: E402

ipc.start_service = lambda: None

from PySide6 import QtCore, QtGui  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.window import app  # noqa: E402

catalog.connected = lambda: []
bad, warned = [], []
QtGui.QAccessible.setActive(True)
qt = app.application()
QtCore.qInstallMessageHandler(lambda kind, context, text: warned.append(text) if kind != QtCore.QtMsgType.QtDebugMsg and ".qml" in text else None)
view, bridge = app.window()
live, rooms, shown = ipc.Live(), ipc.Live("scene"), [scene.BLACKWIDOW_V4]


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


def spin(seconds=.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                      "devices": {}, "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind} for d in shown}, "colors": {}})
        rooms.publish({"devices": [asdict(d) for d in shown]})
        bridge.tick()
        qt.processEvents()
        time.sleep(.02)


def faces():
    waiting = [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                yield child
                waiting.append(child)


def texts():
    return [face.text(QtGui.QAccessible.Name) for face in faces()]


def press(name):
    face = next(f for f in faces() if f.text(QtGui.QAccessible.Name) == name and f.role() == QtGui.QAccessible.Button)
    face.actionInterface().doAction(QtGui.QAccessibleActionInterface.pressAction())
    spin(.3)


def shot(name):
    if os.environ.get("V4_SHOTS"):
        for width, height in ((1440, 900), (820, 520)):
            view.resize(width, height)
            spin(.8)
            view.grabWindow().save(f"{os.environ['V4_SHOTS']}/echo-{name}-{width}.png")
        view.resize(1440, 900)
        spin(.2)


view.show()
view.resize(1440, 900)
spin(1)
bridge.open(scene.BLACKWIDOW_V4.id)
spin(.5)
three = {e["name"]: e for e in bridge.effects if e["name"] in ("silence", "elsewhere", "sealed")}
check("found", {e["group"] for e in three.values()} == {"Wonders"} and len(three) == 3, f"{[(e['name'], e['group']) for e in three.values()]}")

bridge.putEffect("silence")
spin()
none = [t for t in texts() if "song" in t.lower() and "loudest" in t or t == "Forget them all"]
for best in (0, 5, 10):
    keepsakes.keep([1. if n == best else .3 for n in range(11)], [n / 11 for n in range(11)], [1.] * 11)
spin()
rows = [t for t in texts() if "It was loudest" in t]
shot("silence")
press(rows[0]) if rows else None
asked = json.loads(ipc.collect("wonder") or "{}")
press("Forget them all")
left = [t for t in texts() if "It was loudest" in t]
check("songs", not none and [r.split("loudest ")[1] for r in rows] == ["at the end.", "in the middle.", "at the beginning."] and asked == {"pattern": "silence", "again": 2} and not left
      and not keepsakes.read()["songs"], f"{none} {rows} {asked} {left}")

bridge.putEffect("elsewhere")
spin()
shot("elsewhere")
answers = set(keepsakes.SIGNALS.values())
bridge.putEffect("sealed")
spin()
empty = "The letter is sealed when this effect shows on your lights." in texts()
one = keepsakes.seal()
keepsakes.mark(won=3, lost=1)
spin()
sealed = texts()
shot("sealed")
SURE, code = "How can I be sure that it was not changed?", keepsakes.sign(one)
press(SURE)
proof = [t for t in texts() if code in t]
shot("sure")
press(SURE)
hidden = not any(code in t for t in sealed + texts())
fader = [f for f in faces() if f.text(QtGui.QAccessible.Name) == "Days until the letter opens" and f.role() == QtGui.QAccessible.Slider]
view.rootContext().contextProperty("Q").setDays(3)  # what the fader calls. No slider of the app takes a value from a screen reader, only its keys
spin()
days = keepsakes.read()["letter"]["opens"] - keepsakes.today()
said3 = "3 days" in texts()
press("Tell me now")
asking = texts()
shot("asking")
wrong = next(name for name in keepsakes.SIGNALS if name != one["signal"])
press(keepsakes.SIGNALS[wrong])
opened = texts()
shot("opened")
hidden = hidden and not any(code in t or one["salt"] in t for t in opened)
press(SURE)
made = [t for t in texts() if code in t and one["salt"] + one["signal"] in t]
shot("opened-sure")
truth = "It followed h" + keepsakes.SIGNALS[one["signal"]][1:] + "."
press("Seal a new letter")
parts = {"empty": empty, "sealed": "The letter is sealed" in sealed, "hidden": hidden, "proof": len(proof) == 1 and proof[0].count(". ") == 0, "made": len(made) == 1, "14 days": "14 days" in sealed, "answers": not answers & set(sealed), "fader": len(fader) == 1, "asked": answers < set(asking),
         "truth": truth in opened, "guess": any(t.startswith("Your guess was: h") for t in opened)}
check("letter", all(parts.values()) and "14 days" in sealed and not answers & set(sealed) and days == 3 and said3 and answers < set(asking) and "I don't know" in asking
      and truth in opened and any(t.startswith("Your guess was: h") and "in 3, " in t and "too few" in t for t in opened) and keepsakes.read()["letter"] is None,
      f"{[name for name, good in parts.items() if not good]} {days} {said3} {[t for t in opened if 'guess' in t]}")
bridge.putEffect("wave")
spin()
check("other", not [t for t in texts() if "letter is sealed" in t.lower() or "songs" in t.lower() or t == "Tell me now"])
check("quiet", not warned, f"{warned[:3]}")
view.setSource(QtCore.QUrl())
shutil.rmtree(TMP, ignore_errors=True)
print("FAILED: " + ", ".join(bad) if bad else "All good")
sys.exit(bool(bad))
