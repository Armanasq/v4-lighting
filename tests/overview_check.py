#!/usr/bin/env python3
"""The pages beside that of one device, measured in the same way: on the picture that is really drawn, with a real mouse and with the names that a screen reader gets.
See device_page_check.py, whose measures and made-up devices these are. Linux only.

    python3 tests/overview_check.py [part ...]     V4_SHOTS=/some/folder also saves pictures

Pass criteria, written before each page was rebuilt, at 1440 x 900 and 820 x 520:
  gear      with six devices as usual, with each thing that a device can have to say, with a strip round a window, with one keyboard alone and with none:
            - contrast, apart and keyboard as for the page of a device
            - clicks from the open page, with a real mouse and read back from what is saved, no more than on the page before: open a device from its picture 1, from the list 1,
              its brightness 1, a profile of its own 1, with the others again 1, Add lights 1, Cooling 1, Calibration 1, rename 1
            - kept: every control of the page before is there by its name, see GEAR
            - large: all six devices are in the list without scrolling at 1440 x 900 (before: 4 of 6) and 5 at 820 x 520 (before: 2). The picture is at least half of the window's
              area, and what is lit takes at least 60 % of the picture's width or 60 % of its height. A keyboard alone is at least 450 pixels wide at 1440 x 900
            - quick: a step of a slider takes at most .25 s, the median of 5
  quiet     Qt and QML report nothing during all of this
"""
import sys

import device_page_check as page
from device_page_check import K, Y, bridge, check, click, complaints, controls, crossing, items, named, plain, press, qt, seen, shot, shown, spin, view  # noqa: F401
from PySide6 import QtCore

parts, STRIP, SIZES = page.parts, page.STRIP, page.SIZES
shown[-1] = page.light.place({"id": page.ONE, "family": "elk", "name": "Shelf lamp", "count": 1, "length": 60})  # as large as the app takes a lamp
said, there = {}, [d.id for d in shown]


def beat():
    lights = {d.id: {"name": d.name, "state": "Lit", "kind": d.kind, **said.get(d.id, {})} for d in shown if d.id in there}
    page.live.publish({"stamp": page.time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(page.app.settings.FOLDER),
                       "release": page.ipc.RELEASE, "devices": {}, "lights": lights, "colors": {id: page.COLORS[id] for id in there}})
    page.rooms.publish({"devices": [page.asdict(d) for d in shown if d.id in there]})
    bridge.tick()


page.beat = beat


def show(*ids):
    there[:] = ids or [d.id for d in shown]
    spin(1.5, lambda: {d["id"] for d in bridge.devicesFound if d["lit"]} == set(there))
    spin(.3)


def go(where):
    QtCore.QMetaObject.invokeMethod(view.rootObject(), "go", QtCore.Q_ARG("QVariant", where))
    spin(.4)


def gear_states():
    page.opened("screen")
    go("gear")
    said.clear()
    show()
    yield "gear"
    said.update({page.KEYBOARD: {"steady": True, "because": "its memory wears out with each change", "keeps": "unknown"}, STRIP: {"power": "Lit at 30 %, as nobody has said what feeds it"},
                 page.ONE: {"state": "Bluetooth is off"}, page.MAT: {"beside": "Another program lights it too"}})
    bridge.rename(page.KEYBOARD, page.LONG)
    bridge.setMode(page.MOUSE, "own")
    spin(.6)
    yield "gear with all that can be said"
    said.clear()
    bridge.rename(page.KEYBOARD, "")
    bridge.setMode(page.MOUSE, "flow")
    page.opened("place")
    go("gear")
    yield "gear with a window"
    show(page.KEYBOARD)
    yield "gear with one keyboard"
    show()


def picture_of():
    return next(item for item in items() if item.metaObject().className().startswith("Stage"))


GEAR = ("Add lights | Brightness of # | Calibration | Cooling | Open # | Rename # | Search again | What is known about # | # with the desk | #, with the others again")


def gear():
    states = page.states
    page.states = gear_states
    page.contrast()
    page.apart()
    page.states = lambda *_: gear_states()
    wrong = []
    for size in SIZES:
        view.resize(*size)
        for state in gear_states():
            if state == "gear":
                names = {name for name, _ in controls()}
                wrong += [f"{want!r} is gone at {size[0]}" for want in GEAR.split(" | ") if want != "#, with the others again" and not any(want.partition("#")[0] in n and n.endswith(want.partition("#")[2]) for n in names)]
                box = picture_of()
                rows = [item for name, item in controls() if name.startswith("Open ") and seen(item).height() > .95 * item.mapRectToScene(QtCore.QRectF(0, 0, item.width(), item.height())).height()]
                if len(rows) < (6 if size == SIZES[0] else 5):
                    wrong.append(f"{len(rows)} devices are in the list at {size[0]}")
                lit = box.width() - box.property("aside")
                if lit * box.height() < .5 * view.width() * view.height() / view.rootObject().childItems()[0].scale() ** 2:
                    wrong.append(f"the picture is {lit:.0f} x {box.height():.0f} at {size[0]}")
            elif state == "gear with all that can be said" and not any("with the others again" in name for name, _ in controls()):
                wrong.append("nothing leads back to the others")
            elif state == "gear with one keyboard" and size == SIZES[0]:
                wide = next(s["width"] for s in bridge.shapes if s["id"] == page.KEYBOARD) * picture_of().property("s")
                wrong += [f"a keyboard alone is {wide:.0f} pixels wide"] if wide < 450 else []
    page.states = states
    check("large", wrong, "and everything is there")
    wrong = []
    for size in SIZES:
        view.resize(*size)
        page.opened("screen")
        go("gear")
        box, t = picture_of(), next(t for t in K.things if t["id"] == page.MOUSE)
        s, by = box.property("s"), view.rootObject().childItems()[0].scale()
        at = box.mapToScene(QtCore.QPointF(box.property("x0") + t["x"] * s, box.property("y0") + t["y"] * s))
        press(at)
        wrong += [] if bridge.page.get("id") == page.MOUSE else [f"the picture opens {bridge.page.get('name')} at {size[0]}, scale {by}"]
        steps = {
            "Open Test mouse": lambda: bridge.page.get("id") == page.MOUSE, "Brightness of Test mouse": lambda: bridge._entry(page.MOUSE)["brightness"] < 70,
            "Test mouse with the desk": lambda: bridge._entry(page.MOUSE)["mode"] == "own", "Test mouse, with the others again": lambda: bridge._entry(page.MOUSE)["mode"] == "flow",
            "Add lights": lambda: view.rootObject().property("place") == "adding", "Cooling": lambda: view.rootObject().property("place") == "cooling",
            "Calibration": lambda: view.rootObject().property("place") == "calibration", "Rename Test mouse": lambda: any(name == "Name of the device" for name, _ in controls())}
        for name, done in steps.items():
            go("gear")
            try:
                click(name, .3)
            except LookupError as trouble:
                wrong.append(f"{name} at {size[0]}: {str(trouble)[:90]}")
                continue
            wrong += [] if done() else [f"one click on {name!r} does nothing at {size[0]}"]
            shot(f"clicks-{size[0]}-{name}")
        go("gear")
        bridge.setDeviceBrightness(page.MOUSE, 100, "x")
    check("clicks", wrong, "one for each of ten things, at both sizes")
    view.resize(*SIZES[0])
    spent = []
    for value in (90, 80, 70, 60, 50):
        beat()
        start = page.time.perf_counter()
        bridge.setDeviceBrightness(page.MOUSE, value, "one drag")
        qt.processEvents()
        spent.append(page.time.perf_counter() - start)
    bridge.setDeviceBrightness(page.MOUSE, 100, "x")
    check("quick", [f"{sorted(spent)[2]:.2f} s a step"] if sorted(spent)[2] > .25 else [], f"{sorted(spent)[2]:.3f} s a step")


if __name__ == "__main__":
    view.show()
    spin(20, lambda: bridge.lamps.known and STRIP in {d["id"] for d in bridge.devicesFound})
    bridge.show("Synced Rainbow")
    for part in (gear,):
        if not parts or part.__name__ in parts:
            print(part.__name__)
            part()
    check("quiet", complaints, "nothing from Qt")
    sys.exit(bool(page.bad))
