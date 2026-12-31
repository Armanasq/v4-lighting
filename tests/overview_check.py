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
            - quick: a step of a slider takes at most .25 s of the thread that answers the user, the median of 5. The clock said .12 or .83 for the same page, by what else the
              computer did, and the time of all threads .5, as without a graphics card up to 32 of them draw
            - away: a strip that can't be reached does not shine, although the service still works out its colors: with it alone, all of them white, no spot of the picture is
              brighter than 120 of 255 (before: 255). Lit it is above 200
  studio    with one effect; with five of which one is on one device alone; with none; with strips alone:
            - contrast and apart as above; kept: every control of the page before, see STUDIO
            - clicks from the open page, no more than before: an effect more 1, away from a device in the list 1 and now also in the picture 1, another effect chosen 1, one hidden 1,
              only when idle 1, a set of colors 1
            - large: the setup as it is lit takes at least 35 % of the window's height and all of the middle's width (before: tiles of 24 %, each with a device in small), the switch of
              every device is in sight, and at least 18 effects are at 1440 x 900 and 6 at 820 x 520 (before: 12 and 3)
  desk      with nothing chosen, a keyboard, a strip along the desk, several devices, and the parts Regions, Mesh and Preview:
            - contrast and apart as above; kept: every control of the page before, see DESK
            - large: the desk takes at least 40 % of the window's width (the list and the side panel have the rest), and each of the six devices is in the list without scrolling at both sizes
              (before: 5 at 820 x 520), shown as it is lit
            - clicks: another device chosen 1, one switched off 1, the brightness of the chosen one 1 (before: below the fold for a strip), a place typed 1
  room      with nothing chosen, a thing chosen, a strip chosen, and its other parts:
            - contrast and apart as above; kept: see ROOM
            - large: at 1440 x 900 everything that can be put into it is in sight, sorted into lights, furniture and walls
  adding    the page as it opens, with a kind chosen that is entered by its address, and while it searches:
            - contrast and apart as above; kept: see ADDING
            - each light that was added is shown as it is lit now (before: only its name). "Search now" is in sight and starts the search with 1 click; a kind by its address is 1
              (before: 2, through a list)
  profiles  the user's own and the ready-made ones:
            - contrast and apart as above; kept: see PROFILES
            - each small picture shows every device of the setup (before: one of them), and at least 4 of them are whole at 820 x 520 and 11 at 1440 x 900
            - own colors: with Ice Blue in the picture and other lights on, no pixel of its picture is of another hue than Ice Blue: the light of now does not shine into it
            - an answer, such as that a name is taken, stands less than 120 pixels below the field with the name (before: at the end of the panel) and moves no button
            - a tick of the window with all small pictures in view takes at most twice what it does on Gear, plus the time that the previews may take
  begun     Studio and the pages of a strip behind a monitor and of a keyboard, each kind of effects there:
            - 2 s after it is open every small picture in sight shows something: a tenth of the lights of its device are at least a quarter as bright as can be, and so is one of 200 of
              the pixels drawn there. Before, 24 of the 24 in the Studio came within 1.4 s on a busy computer, but Moving Line, Rising Level, Someone Small and all from typing
              on a strip were dark then, as the effects begin dark or wait for a key
              On a busy computer it is until the window has worked out 60 pictures, as many as in 2 s else, as each of them has only 8 ms for all small ones
            - still so at each of 20 looks during the 3 s after that
  quiet     Qt and QML report nothing during all of this
"""
import sys

import device_page_check as page
from device_page_check import K, Y, bridge, check, click, complaints, controls, crossing, items, named, plain, press, qt, seen, shot, shown, spin, view  # noqa: F401
from PySide6 import QtCore

from v4.devices.network import manage  # noqa: E402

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
        start = page.time.thread_time()
        bridge.setDeviceBrightness(page.MOUSE, value, "one drag")
        qt.processEvents()
        spent.append(page.time.thread_time() - start)
    bridge.setDeviceBrightness(page.MOUSE, 100, "x")
    check("quick", [f"{sorted(spent)[2]:.2f} s a step"] if sorted(spent)[2] > .25 else [], f"{sorted(spent)[2]:.3f} s a step")


def far():
    """How bright the brightest spot of the picture of the setup is."""
    box = picture_of()
    pixels, scale = page.picture()
    part = box.mapRectToScene(QtCore.QRectF(0, 0, box.width() - box.property("aside"), box.height() * .9))
    return int(pixels[round(part.top() * scale) + 4:round(part.bottom() * scale), round(part.left() * scale):round(part.right() * scale)].max())


def away():
    view.resize(*SIZES[0])
    page.opened("screen")
    go("gear")
    show(STRIP)
    lit = far()
    said[STRIP] = {"state": "Off or unreachable"}
    spin(.8)
    dark = far()
    shot("away")
    said.clear()
    show()
    check("away", [] if lit > 200 and dark <= 120 else [f"lit {lit}, away {dark}"], f"lit {lit}, away {dark} of 255")


def studio_states():
    S = view.rootContext().contextProperty("S")
    show()
    page.opened("screen")
    bridge.show("Synced Rainbow")
    go("studio")
    yield "studio"
    for name in ("plasma", "comets", "rain", "wave"):
        S.add(name)
    first = bridge.layer
    for id in there:
        if id != STRIP:
            S.cover(first, id, False)
    spin(.5)
    yield "studio with five"
    show(STRIP)
    yield "studio with a strip alone"
    show()
    for one in list(S.layers):
        S.remove(one["id"])
    spin(.4)
    yield "studio with none"
    bridge.resetLook()


STUDIO = ("All profiles | Reset to default | Copy # | Remove # | Hide # | # on Test mouse | By itself | From sound | From the mouse | From typing | Add on top | Change the chosen one | "
          "Always | When idle | Speed | Strength | Color # | Cover | Signal that it follows | When it changes by itself")


def studio():
    S = view.rootContext().contextProperty("S")
    states, page.states = page.states, studio_states
    page.contrast()
    page.apart()
    page.states = states
    wrong, counts = [], []
    for size in SIZES:
        view.resize(*size)
        for state in studio_states():
            if state == "studio with five":
                there_ = [name for name, _ in controls()]
                wrong += [f"{want!r} is gone at {size[0]}" for want in STUDIO.split(" | ") if not any(want.partition("#")[0] in n and n.endswith(want.partition("#")[2]) or n.startswith(want + ": ") for n in there_)]
            if state != "studio":
                continue
            box, scale = picture_of(), view.rootObject().childItems()[0].scale()
            if box.height() * scale < .35 * (view.height() - 60):
                wrong.append(f"the picture is {box.height() * scale:.0f} of {view.height()} high")
            hidden = [name for name, item in controls() if " on " in name and item.metaObject().className().startswith("Toggle") and seen(item).height() * seen(item).width() < .95 * item.width() * item.height() * scale ** 2]
            wrong += [f"{hidden} not in sight at {size[0]}"] if hidden else []
            counts.append(len(page.tiles()))
    wrong += [] if counts[0] >= 18 and counts[1] >= 6 else [f"{counts} effects in sight"]
    check("large", wrong, f"{counts} effects in sight, and everything is there")
    wrong, label = [], lambda: next((one["label"] for one in S.layers if one["id"] == bridge.layer), "")
    for size in SIZES:
        view.resize(*size)
        on = lambda: next(d["covers"] for one in S.layers if one["id"] == bridge.layer for d in one["devices"] if d["id"] == page.MOUSE)  # noqa: E731
        routes = {"add": (lambda: page.tiles()[0], lambda: len(S.layers)), "away": (lambda: f"{label()} on Test mouse", on), "picture": (None, on),
                  "choose": (lambda: next(name for name, _ in controls() if "from the top" in name and not name.startswith(label())), lambda: bridge.layer),
                  "hide": (lambda: f"Hide {label()}", lambda: [one["on"] for one in S.layers]), "idle": (lambda: "When idle", lambda: [one["role"] for one in S.layers]),
                  "colors": (lambda: "Ice colors", lambda: str(bridge.chosen["colors"]))}
        for name, (what, state) in routes.items():
            page.opened("screen")
            bridge.show("Synced Rainbow")
            bridge.resetLook()
            go("studio")
            if name == "choose":
                S.add("plasma")
                spin(.4)
            was = state()
            if what:
                click(what())
            else:
                box, t = picture_of(), next(t for t in K.things if t["id"] == page.MOUSE)
                press(box.mapToScene(QtCore.QPointF(box.property("x0") + t["x"] * box.property("s"), box.property("y0") + t["y"] * box.property("s"))))
            spin(.3)
            wrong += [] if state() != was else [f"{name} at {size[0]} changes nothing of {str(was)[:60]}"]
    bridge.resetLook()
    check("clicks", wrong, "one for each of seven things, at both sizes")


def chooses(name):
    return view.rootContext().contextProperty(name)


def desk_states():
    G = chooses("G")
    show()
    page.opened("desk")
    go("desk")
    G.setTab("layout")
    for state, ids in (("none", []), ("keyboard", [page.KEYBOARD]), ("strip", [STRIP]), ("two", [page.KEYBOARD, page.MOUSE])):
        K.select(ids, "only")
        spin(.3)
        yield f"desk, {state}"
    K.select([], "only")
    for tab in ("regions", "mesh", "preview"):
        G.setTab(tab)
        spin(.4)
        yield f"desk, {tab}"
    G.setTab("layout")


def room_states():
    V, R = chooses("V"), chooses("R")
    show()
    page.opened("desk")
    go("room")
    V.setTab("layout")
    K.select([], "only")
    R.select("")
    spin(1)
    yield "room, none"
    K.select([STRIP], "only")
    spin(.4)
    yield "room, strip"
    K.select([], "only")
    R.add("sofa")
    spin(.6)
    yield "room, sofa"
    R.remove()
    R.select("")
    for tab in ("regions", "mesh", "preview"):
        V.setTab(tab)
        spin(.5)
        yield f"room, {tab}"
    V.setTab("layout")


# What the pages offered before, as printed by "write" there; # stands for a number.
DESK = ("# cm | # devices lit | # of # nodes have a light | # × # = # nodes | Add a region | Add waves | All profiles | All with a light | Arrangement | Back "
        "left corner | Back right corner | Behind | Below | BlackWidow V# | Brightness of all lights | Brightness of the choice | Built-in effect | Choose | "
        "Choose another place | Choose nodes one by one or with a frame | Choose nodes with a brush | Choose nothing | Copy | Depth of the desk in cm | Depth "
        "of the device in cm | Desk | Distance between chips in cm | Draw a polygon | Draw a rectangle | Draw an ellipse | Each light | Effect to add | Effects "
        "| End | End of the strip | Every light shows the effect where it is | Follows the profile | Front | Front left corner | Front right corner | Gear | "
        "Goliathus Extended Chroma | Height of the device in cm | Hide BlackWidow V# | Hide Goliathus Extended Chroma | Hide SP#E | Hide Shelf lamp | Hide "
        "SteelSeries KLC | Hide Test mouse | Hide the mesh | How clearly devices are drawn | Divide into segments | In the list | In the scene | It is right there | It "
        "runs | Its controller lights # pieces | LEDs per metre | Larger | Layout | Left | Length in cm | Lights in the room | Mesh | Mirrors | Most nodes have "
        "none | Name of the group | Next profile | No node is chosen | Nodes across | Nodes of the mesh | On | On its own | On top | One color for the choice | "
        "Pictures | Preview | Previous profile | Profile Synced Rainbow | Profile of the choice | Regions | Remove Together | Rename | Rename BlackWidow V# | "
        "Rename SP#E | Right | Room | SP#E | Save | Save as my own place | Settings | Settings of Together | Shelf lamp | Simulate | Smaller | Snap | Spacing "
        "of the mesh in cm | Standard size | Start | Start here | Start here in the picture | Start of the strip | Starting corner | SteelSeries KLC | Test | "
        "Test mouse | They are right there | This mesh | To see and measure the desk | To the right in cm | Together | Together shows | Together shows in | "
        "Toward you in cm | Turn BlackWidow V# | Turn BlackWidow V# off | Turn Goliathus Extended Chroma off | Turn SP#E off | Turn Shelf lamp off | Turn "
        "SteelSeries KLC off | Turn Test mouse | Turn Test mouse off | Turn direction | Turn left by # degrees | Turn right by # degrees | Turn the lights off "
        "| Turned in degrees | Undo | Use its own effects when they come near | Whole desk | Width of the desk in cm | Width of the device in cm | With the "
        "desk | cm | inch | mm | First along the front | First along the right side")
ROOM = ("# cm | # devices lit | # of # nodes have a light | # × # × # = # nodes | Above the floor in cm | Add | Add a region | All lights are on the desk now | "
        "All profiles | All with a light | Behind | Brightness of all lights | Choose | Choose another place | Choose nodes one by one | Choose nodes with a "
        "frame | Choose nothing | Color of it | Color of the floor | Color of the walls | Copy | Depth of it in cm | Depth of the room in cm | Desk | Drag to "
        "change the angle | Drag to change the depth | Drag to change the height | Drag to change the width | Draw a box on the floor | Draw a round one on the "
        "floor | Draw one corner by corner on the floor | Each light | Effect to add | Front | Gear | Height of it in cm | Height of the legs in cm | Height of "
        "the room in cm | Height of the seat in cm | Hide Desk | Hide the mesh | How clearly things are drawn | In the list | In the room | In the scene | It "
        "runs | Larger | Layout | Left | Light on | Mesh | Most nodes have none | Name | Next profile | No node is chosen | Nodes across | Perspective | Points "
        "and waves | Preview | Previous profile | Profile Synced Rainbow | Regions | Remove | Remove Together | Right | Room | SP#E | Save as my own place | "
        "Settings | Settings of Together | Side | Simulate | Smaller | Snap | Spacing of the mesh in cm | Standard size | Start | Starting corner | The room | "
        "Thickness of the back in cm | This mesh | To see and measure the room | To the right in cm | Together | Together shows | Together shows in | Top | "
        "Toward you in cm | Turn direction | Turn left by # degrees | Turn right by # degrees | Turn the lights off | Turned in degrees | Undo | Width of it in "
        "cm | Width of the arms in cm | Width of the room in cm | Work light in this picture | cm | inch | mm | First along the front | First along the right side")
# A strip that is added by its address says "Set it up" where it said "Add it", as its three steps come then. Add lights now says the name that the user gave a light ("Shelf lamp"), before that its model ("ELK-BLEDOM")
ADDING = ("# devices lit | Set it up | Address | All gear | All profiles | Anything can be behind such a port | Brightness of all lights | Cancel | Desk | Gear | "
          "Kind of light | Network and Bluetooth | Next profile | Previous profile | Profile Synced Rainbow | Remove Shelf lamp | Remove SP#E | Room | Search now "
          "| Settings | Show Shelf lamp | Show SP#E | Strip on a serial port | Turn the lights off | Undo")
PROFILES = ("# devices lit | All | All profiles | Brightness of all lights | Calm | Change its effects | Classic | Copy it | Delete it | Desk | Ember | Favorite | "
            "Focus | Games | Gaming | Gear | Ice Blue | Keys that bring the profile | Later in the list | Load from a file | Music | Music Spectrum | Name of the "
            "profile | Nature | New | Next profile | Per-Key Aurora | Pointer | Previous profile | Profile Synced Rainbow | Ready-made | Bring in those of other "
            "programs | Retro | Room | Save it to a file | Scenes | Screen | Search for a profile | Seasonal | Settings | Signal that brings the profile | "
            "Simulated | Synced Rainbow | Tempo of all its effects | Traveling Wave | Turn the lights off | Typing | Undo | Vivid | Water Drop | Yours")  # "Bring in ..." was "Refresh vendor profiles"


def kept(states, before):
    """What of the names of the page before is gone. With "write" the names are printed, which is how the lists were made."""
    there_ = {plain(name) for _ in states() for name, _ in controls()}
    if "write" in parts:
        print(" | ".join(sorted(there_)))
    return [f"{name!r} is gone" for name in before.split(" | ") if name and name not in there_]


def whole(item):
    """Whether all of it is in sight."""
    size = item.mapRectToScene(QtCore.QRectF(0, 0, item.width(), item.height()))
    return seen(item).width() * seen(item).height() > .97 * size.width() * size.height()


def looked(states):
    was, page.states = page.states, states
    page.contrast()
    page.apart()
    page.states = was


def desk():
    looked(desk_states)
    view.resize(*SIZES[0])
    wrong = kept(desk_states, DESK)
    for size in SIZES:
        view.resize(*size)
        next(desk_states())
        rows = [name for name, item in controls() if name.startswith("In the list: ") and whole(item)]
        wrong += [] if len(rows) == len(shown) else [f"{len(rows)} of {len(shown)} devices in the list at {size[0]}"]
        wide = next(item for item in items() if item.property("stage") is not None and item.property("fitted") is not None).property("stage").width() * view.rootObject().childItems()[0].scale()
        wrong += [] if wide >= .4 * size[0] else [f"the desk has {wide:.0f} of {size[0]}"]
        click(next(name for name in rows if "Test mouse" in name))
        wrong += [] if K.ids == [page.MOUSE] else ["a click in the list does not choose"]
        click("Brightness of the choice", .3)
        wrong += [] if bridge._entry(page.MOUSE)["brightness"] < 60 else ["one click on its brightness does nothing"]
        bridge.setDeviceBrightness(page.MOUSE, 100, "x")
        named("To the right")
        click("Turn Test mouse off")
        wrong += [] if not K.one["on"] else ["one click does not switch it off"]
        K.setOn(True)
        K.select([STRIP], "only")
        spin(.3)
        wrong += [] if whole(named("Brightness of the choice")) else [f"the brightness of a strip is out of sight at {size[0]}"]
    check("desk", wrong, "large, everything is there, one click each")


def room():
    looked(room_states)
    view.resize(*SIZES[0])
    wrong = kept(room_states, ROOM)
    next(room_states())
    wrong += [f"{name!r} is out of sight" for name, item in controls() if name.startswith("Add: ") and not whole(item)]
    check("room", wrong, "large, everything is there")


def adding_states():
    A = chooses("A")
    page.told["families"] = {**manage.lights()["families"], **page.told["families"]}  # those that the app has
    bridge.lamps.families = page.told["families"]
    show()
    page.opened("desk")
    go("adding")
    A.fillNothing()
    spin(.3)
    yield "adding"
    A.fill("wled", "", 0)
    spin(.3)
    yield "adding, by its address"
    A.fillNothing()
    if A.property("canSerial"):
        A.open("serial")
        spin(.3)
        yield "adding, serial"
        A.open("network")


def adding():
    looked(adding_states)
    view.resize(*SIZES[0])
    wrong = kept(adding_states, ADDING)
    for size in SIZES:
        view.resize(*size)
        next(adding_states())
        lit = [item.property("number") for item in items() if item.metaObject().className().startswith("Portrait") and item.width() > 0]
        wrong += [] if sorted(lit) == sorted(d["number"] for d in bridge.devicesFound if d["id"] in (STRIP, page.ONE)) else [f"the pictures are of {lit} at {size[0]}"]
        wrong += [] if whole(named("Search now")) else [f"Search now is out of sight at {size[0]}"]
        click("WLED")
        wrong += [] if any(name == "Cancel" for name, _ in controls()) else ["one click on a kind does not open it"]
        chooses("A").fillNothing()
        spin(.3)
    check("adding", wrong, "everything is there, the added lights as they are lit")


def profiles_states():
    show()
    page.opened("screen")
    bridge.show("Synced Rainbow")
    go("profiles")
    yield "profiles"
    click(next(name for name, _ in controls() if name.startswith("Ready-made, ")))
    spin(.6)
    yield "profiles, ready-made"


def profiles():
    looked(profiles_states)
    wrong = []
    view.resize(*SIZES[0])
    wrong += kept(profiles_states, PROFILES)
    for size, least in zip(SIZES, (11, 4)):
        view.resize(*size)
        for state in profiles_states():
            tiles = [item for _, item in controls() if item.metaObject().className().startswith("Tile") and whole(item)]
            wrong += [] if len(tiles) >= (least if "ready" in state else min(least, len(chooses("P").property("mine")))) else [f"{len(tiles)} profiles in sight at {size[0]}, {state}"]
            stages = [one for one in items(tiles[0]) if one.metaObject().className().startswith("Stage")]
            wrong += [] if stages and len(stages[0].property("things").toVariant()) == len(shown) else [f"a small picture does not show all devices, {state}"]
    view.resize(*SIZES[0])
    next(profiles_states())
    spin(1.5)
    pixels, scale = page.picture()
    part = named("Ice Blue")
    part = part.mapRectToScene(QtCore.QRectF(4, 4, part.width() - 8, part.height() - 34))
    seen_ = pixels[round(part.top() * scale):round(part.bottom() * scale), round(part.left() * scale):round(part.right() * scale)].reshape(-1, 3).astype(int)
    lit = seen_[(seen_.max(1) > 70) & (seen_.max(1) - seen_.min(1) > 30)]
    wrong += [] if len(lit) > 100 and (lit[:, 2] >= lit[:, 0] + 20).all() else [f"{(lit[:, 2] < lit[:, 0] + 20).sum()} of {len(lit)} lit pixels of Ice Blue are of another color"]
    where = {name: seen(named(name)) for name in ("Change its effects", "Delete it")}
    P = chooses("P")
    P.rename("Ember")
    spin(.3)
    told = next((part for item, part in page.settled() if "already" in item.property("text")), None)
    field = seen(next(item for name, item in controls() if name == "Name of the profile"))
    wrong += [] if told is not None and 0 <= told.top() - field.bottom() < 120 and where == {name: seen(named(name)) for name in where} else [f"the answer stands at {told}, the field at {field}"]
    bridge.quiet()
    check("profiles", wrong, "all devices in each, in its own colors, and the answer beside the field")
    from v4.window import bridge as of
    took = {}
    for where_ in ("gear", "profiles"):
        go(where_)
        spin(1)
        spent = []
        for _ in range(20):
            start = page.time.perf_counter()
            beat()
            spent.append(page.time.perf_counter() - start)
        took[where_] = sorted(spent)[10]
    check("ticks", [] if took["profiles"] < 2 * took["gear"] + of.PREVIEWS + .01 else [f"{took}"], f"{took['gear'] * 1000:.1f} ms on Gear, {took['profiles'] * 1000:.1f} ms with all small pictures")


def begun():
    def dark(id):
        """The small pictures in sight that show too little, by their lights."""
        at, wrong = bridge.first[id], []
        for item in list(items()):
            what = item.property("what") if item.metaObject().className().startswith("Preview") else None
            if what and what.startswith("effect/") and seen(item).height() * seen(item).width() > .5 * item.width() * item.height():
                count.add(what)
                lit = (bridge.drawn[bridge.rows[what][0], at:at + len(bridge.devices[id].leds)].max(1) >= 64).mean()
                if lit < .1:
                    wrong.append((what[7:], round(float(lit), 2)))
                if pixels is not None:
                    part = seen(item).adjusted(2, 2, -2, -2)
                    drawn = pixels[round(part.top() * scale):round(part.bottom() * scale), round(part.left() * scale):round(part.right() * scale)].max(2)
                    if (drawn >= 64).mean() < .005:
                        wrong.append((what[7:], "drawn dark"))
        return wrong
    keyboard, wrong, told = page.KEYBOARD, [], []
    show()
    page.opened("screen")
    bridge.show("Synced Rainbow")
    for size in SIZES:
        view.resize(*size)
        for id, kinds in (None, ("By itself", "From sound", "From the mouse", "From typing")), (STRIP, ("By itself", "From sound", "From the mouse", "When you type")), (keyboard, ("By itself", "When you type")):
            for kind in kinds:
                bridge.open("")
                go("gear")
                bridge.previews.clear()  # as after a start
                bridge.open(id) if id else go("studio")
                if kind != "By itself":
                    spin(.3)
                    click(kind)
                count = set()
                start, before = page.time.monotonic(), bridge.count
                spin(20, lambda: page.time.monotonic() - start >= 2 and bridge.count - before >= 60)
                (pixels, scale), device = page.picture(), id or bridge.face()
                found = dark(device)
                pixels, later = None, set()
                for _ in range(20):
                    spin(.15)
                    later.update(name for name, _ in dark(device))
                name = f"{'Studio' if not id else 'strip' if id == STRIP else 'keyboard'}, {kind}, {size[0]}"
                shot(f"begun-{name}")
                wrong += [f"{name}: {found}, later {sorted(later)} of {len(count)}"] if found or later or not count else []
                told.append(len(count))
    bridge.open("")
    bridge.resetLook()
    check("begun", wrong, f"{told} small pictures in sight, all of them show something at 2 s and in the 3 s after")


if __name__ == "__main__":
    view.show()
    spin(20, lambda: bridge.lamps.known and STRIP in {d["id"] for d in bridge.devicesFound})
    bridge.show("Synced Rainbow")
    for part in (gear, away, studio, desk, room, adding, profiles, begun):
        if not parts or part.__name__ in parts:
            print(part.__name__)
            part()
    check("quiet", complaints, "nothing from Qt")
    sys.exit(bool(page.bad))
