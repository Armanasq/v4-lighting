#!/usr/bin/env python3
"""The effects for strips in the real window, off screen, with a made-up strip and keyboard. No service is started and no device is touched. About 10 seconds.

    python3 tests/strips_window_check.py          V4_SHOTS=/some/folder also saves screenshots

Pass criteria, written before the first run:
  group     the shelf of effects has a group "For strips" with the eleven of native/strips.h, each once and each with words about it
  ready     the ready-made profiles have a group "Strips"; taking one of each makes a profile of the user's own that the file keeps as it is
  settings  "Moving Line" shows "Direction" and "Tilt upward" only while "Moves" is "Turned", and what was set there is still known after another choice. Every setting
            that shows has its name for a screen reader, and where the line goes comes first
  undo      Undo takes back a change of "Moves" and names it
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"strips-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QT_QPA_PLATFORM="offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

from dataclasses import asdict  # noqa: E402

from v4.core import ipc, looks, scene  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

from PySide6 import QtGui  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.devices.network import light  # noqa: E402
from v4.engine import samples  # noqa: E402
from v4.window import app, bridge as bridges  # noqa: E402

catalog.connected = lambda: []
bad = []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


STRIP = light.place({"id": "banlanx:000000000001", "family": "banlanx", "name": "SP548E", "count": 1, "zone": 100, "length": 5000, "pieces": True})
shown = [scene.BLACKWIDOW_V4, STRIP]
QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
live, rooms = ipc.Live(), ipc.Live("scene")


def spin(seconds=.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                      "devices": {}, "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind} for d in shown}, "colors": {}})
        rooms.publish({"devices": [asdict(d) for d in shown]})
        bridge.tick()
        qt.processEvents()
        time.sleep(.02)


def texts():
    found, waiting = [], [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                found += child.text(QtGui.QAccessible.Name), child.text(QtGui.QAccessible.Description)
                waiting.append(child)
    return found


def shot(name):
    if os.environ.get("V4_SHOTS"):
        for size in ((1440, 900), (820, 520)):
            view.resize(*size)
            spin(2)
            view.grabWindow().save(f"{os.environ['V4_SHOTS']}/window-{name}-{size[0]}.png")
        view.resize(1440, 900)


def main():
    view.show()
    view.resize(1440, 900)
    spin(1)
    group = [e for e in bridge.effects if e["group"] == "For strips"]
    want = "line turning level runners meet fill stack grower parts crossing timer".split()
    check("group", [e["name"] for e in group] == want == list(bridges.GROUPS["For strips"]) and all(len(e["about"]) > 40 for e in group), f"{len(group)} effects: {', '.join(e['label'] for e in group)}")

    ready, wrong = [s for s in samples.SAMPLES if s["category"] == "Strips"], []
    for sample in ready:
        data, problems = looks.clean({"looks": [{"name": sample["name"], "layers": [sample["look"]]}]})
        kept = {key: value for key, value in data["looks"][0]["layers"][0].items() if key != "id"}
        wrong += [(sample["name"], problems, kept)] if problems or kept != sample["look"] else []
    view.rootObject().setProperty("place", "profiles")
    profiles = view.rootContext().contextProperty("P")
    profiles.take("Light Curtain")
    spin()
    mine = looks.find(bridge.store.data, "Light Curtain")
    check("ready", not wrong and "Strips" in profiles.categories and mine and mine["layers"][0]["pattern"] == "line", f"{len(ready)} profiles {wrong or ''}")

    bridge.show("Light Curtain")
    view.rootObject().setProperty("place", "studio")
    spin(1)
    view.rootContext().contextProperty("S").choose(mine["layers"][0]["id"])
    spin(.6)
    names = lambda: [p["name"] for p in bridge.chosen["parameters"]]  # noqa: E731
    plain, seen = names(), texts()
    bridge.setParameter("heading", 3, "")
    bridge.setParameter("tilt", 60, "")
    spin(.6)
    turned, told = names(), texts()
    shot("studio")
    order = turned[:4] == ["heading", "direction", "tilt", "travel"]
    bridge.setParameter("heading", 1, "")
    level = names()
    undo = json.loads(bridge.store.history.read_text(encoding="utf-8"))["done"][-1]["text"]
    kept = looks.find(bridge.store.data, "Light Curtain")["layers"][0]
    named = {"Moves", "Way", "Speed", "Direction", "Tilt upward"}
    check("settings", order and not {"direction", "tilt"} & {*plain, *level} and {"direction", "tilt"} <= {*turned} and kept.get("tilt") == 60 and named <= {*told} and not {"Direction", "Tilt upward"} & {*seen},
          f"{plain}, turned also {sorted({*turned} - {*plain})}; missing names {sorted(named - {*told})}")
    bridge.undo()
    back = looks.find(bridge.store.data, "Light Curtain")["layers"][0]
    check("undo", back.get("heading") == 3 and undo.startswith("Moves"), repr(undo))
    if os.environ.get("V4_SHOTS"):
        view.rootObject().setProperty("place", "profiles")
        spin(1)
        shot("profiles")


try:
    main()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Strips window check:", f"FAIL ({', '.join(bad)})" if bad else "PASS", flush=True)
os._exit(bool(bad))
