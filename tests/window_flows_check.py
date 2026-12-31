#!/usr/bin/env python3
"""Check of the ways through the window that are easy to forget: leaving in the middle, another window or a shortcut that changes
something meanwhile, lights that are off, and what one Undo takes back. The real window and service, with simulated devices, as in
window_check.py, one section at a time.

    /usr/bin/python3 tests/window_flows_check.py [section ...]    V4_SHOTS=/some/folder also saves screenshots

Pass criteria, by section:
arranged  (a room is saved, so its desk names an arrangement)
  rename    "My desk" typed over with "Work" is saved, and the desk in the room is Work
  copy      a copy 180 cm wide is the desk of the room as well: 1800 mm there; choosing Work brings back its 160 cm
  second    with a desk for each arrangement in the room, choosing one leaves both as they are
  delete    of the copy: every desk in the room has the arrangement that is left
  undo      each of these is one step
escape    (a thing in the room is held with the mouse, and Escape pressed)
  still     held, but not moved: the step before, the brightness, stays
  back      moved: it is where it was, and the step before stays
  new       brought from the list: it is gone, and the step before stays
later     (the history is kept when the window is closed)
  desk      a device moved, and another one in the next window: one Undo takes back only the second
  room      the same with things in the room
test      (the button that lets a device blink white)
  off       while the lights are off it says so and nothing blinks, also not once they are on again
  wears     a light that every change wears out never blinks, and the window does not say that it does
  on        with the lights on the keyboard blinks white, and only then the window says that it does
waves     (the button beside "This profile does not answer clicks")
  own       with both devices on a profile of their own: afterwards a profile that shows does answer, and the button is gone
lamps     (two devices with the same name, as two lamps of one kind have)
  same      in the list of lights for a bulb in the room each has an entry of its own, and choosing the second gives the second
typed     (a value is typed, and then the mouse clicks elsewhere without Return)
  profile   a new name for the profile, then a click on another one: the first has the new name, the second keeps its own
  number    a place for the keyboard, then a click on the mousepad in the picture: the keyboard is there, the mousepad stays
  unit      150 cm as the width of the desk, then a click on "mm": 1500 mm
  back      Escape in a number that is being typed: the old one stays, and so does the choice on the desk
  color     00FF00 typed as a color, then a click elsewhere: the effect has it. FF0000 typed, then Escape: it still has 00FF00
grips     (one Undo takes back one thing the user did)
  picked    the first color of an effect picked, then its second one: Undo brings back only the second
  visits    a slider of the settings moved, the page left and opened again, the slider moved again: Undo brings back the first value
hidden    (the effect on the page of a device was hidden, and its strength is at 0)
  color     a color typed for it: it shows, at full strength, in that color. One Undo hides it again
  effect    another effect clicked for the same lights: the same
undone    (looks.json was changed by hand, so there is nothing to go back to)
  says      a click on Undo says why nothing happens
elsewhere (the page of a device is open, and a shortcut chooses another profile)
  settings  the settings shown are those of an effect that the page lists
  undo      the same after an effect was put on and taken back with Undo
dark      (the page of a device while the lights are off)
  lists     it lists the effects of the profile, as it does while they are on
  put       an effect clicked three times is one more in the profile, not three
  own       the keyboard has a profile of its own: a clicked effect goes there, and not into the one of the desk
keyboard  (without a mouse: Space opens a list, then up to 3 times Down or Tab)
  profiles  the keyboard is in the list of profiles
  choice    in the list of profiles for a device on the Desk page
  color     in the picker of a color
            in each of them what has the keyboard has a frame in the color of the lamp, ffdf9e, on its left edge
  remove    Tab goes from an effect of a device to the button that removes it, and Space takes the effect off the keyboard. It stays on
            the mousepad, so it stays in the profile
halfway   (a device is dragged on the desk, and Escape pressed)
  back      it is where it was, as with a thing in the room
strip     (the same with a strip: Escape while the mouse holds it, the mouse goes on by 30 pixels and lets go)
  start     its start, dragged along the edge on the Desk page: the strip is as it was, and the step before stays
  row       a row of its way, dragged up in the list: the same
  corner    a corner of its own, with the strip off the edge: the same
  page      its end, on the page of the strip: the same, and the page stays open; the next Escape closes it
walls     (the desk, 1600 x 800, stands in a room of 4000 x 3500, with its middle at 0, -1300 there: its walls are 1200, 50, 1200 and 2650 mm away)
  numbers   the Desk page says 120, 5, 120 and 265 cm, and that the walls are those of the room. None of them can be typed there, as Room has them
  way       one click there opens Room
  on        with a strip along the walls "Lights in the room" can't be switched off, and the page says that it is the strip
  off       with the strip around the desk it can, and then stays off
  aslant    with the desk at 300, -200 and turned by 30 degrees the corner of the room at 2000, 1750 is drawn at 2447.2, 838.8 from the
            middle of the desk, and every light of the strip along the walls, 10 mm wide, lies 5 mm from one of the drawn walls
  inside    with a desk like that a box of 100 x 100, square to the room and put with its middle 21.5 mm from the wall on the right, comes to lie
            at that wall: at 2375.4, 814.2 from the middle of the desk. A lamp in the corner of the room is still there when the file is read again
again     (a strip on a board without a serial number of its own, with the real service: chosen, lit, put 45 cm from the corner on the desk, with a
          profile of its own. Then the computer "starts again", with the board in another USB socket)
  asks      nothing is sent to the board. Gear shows the strip as not lit and says why, and one click there leads to where its port is chosen
  one       choosing the port lights it again, in its own profile, and in looks.json only the port of this one strip has changed
  older     the same with an entry of an earlier version, which has no id of its own, in the same socket: it keeps the id it had on the desk
  busy      while another program uses the port, Gear shows the strip with that reason, and does not ask for its port
  alone     a strip whose board has a serial number is not asked about while it is unplugged and another device without a number is there
  greets    the switch "Wait until it says that it is a light strip" is there for Adalight alone, and is saved as "greets" for this strip
setup     (setup beside the window, replaced by one that installs nothing)
  failed    its message looks like a failure, whatever the message before was
  worked    its message does not
wishes    (a wall in the room is to have a color)
  kept      the waves that the user put over the profile of the wishes are still there after the next wish
  dark      a device that is switched off on the desk is not counted for it
  stale     the page says how well the lights match, and no longer once a color was changed by hand or a device was moved
measured  (a mouse with a rainbow of 11.07 s of its own is made up, and tapped by a made-up clock)
  anew      its rainbow starts anew, as after unplugging it, after 5 of 10 taps, and is 1.5 s later from then on: the page says so and ends the test;
            no round is saved that is more than .05 s off
  gone      it is unplugged while the taps go on: within 5 s the page no longer asks for them and says why
  off       the lights are switched off while another light is brought in time with the slider: within 5 s the page no longer asks for it and says why
  again     it is gone while its result is shown: Again says that it is not there
  nothing   a test that was stopped before anything was found leaves nothing to take back
  back      "Take it back" after the brightness of a light was measured: the room too has the number from before
shorter   (a strip of 6 m with a chip each 50 mm, its page opened from the Desk page, and there Undo to the 3 m it was before)
  page      the page then shows the strip with the 60 lights that it has, all of them selected, without an error
empty     (nothing that has lights is connected, as at a first start without any)
  desk      the page of all gear, the Desk page and the Room page agree that there is none
  first     Gear, Desk and Room say what to do, with "Search again" and "Add lights" there, in both sizes, and nothing is cut off
  advice    the Calibration page does not say to turn the lights on, which they are
  saved     after the desk was made 10 cm wider its arrangement names no device
  pages     every page opens and its buttons for all devices can be pressed: no error in the window or from Qt
offer     (the service says "fix": "renew": the rules for access have a newer version, and all works. Then "link": Bluetooth lights could be faster. Then both at once)
  short     one line, and "What changes" says in one sentence what the button does before it is there. "Details" shows all of it
  at        in both sizes "2 devices lit" as always, no device asks for anything, and the offer stands on the Gear page once, whole, with its button
"""
import contextlib
import faulthandler
import fcntl
import json
import math
import os
import signal
import subprocess
import sys
import time

import smoke_test as smoke
import window_check as wc
from smoke_test import check

SECTIONS = "arranged", "escape", "later", "test", "waves", "lamps", "typed", "grips", "hidden", "undone", "elsewhere", "dark", "keyboard", "halfway", "strip", "walls", "again", "setup", "wishes", "measured", "shorter", "empty", "offer"
KEYBOARD, PAD = "1532:0287", "1532:0c02"


def start(look="Ice Blue"):
    lights = wc.Bytes()
    wc.display()
    choose(look)
    w = wc.Window()
    w.spin(20, lambda: w.bridge.frame and w.bridge.frame["ready"] and w.bridge.scene_now and not w.bridge.searching)
    w.spin(.5)
    return w, lights


def choose(look):
    """As a shortcut or a terminal does it."""
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", look], check=True, stdout=subprocess.DEVNULL)


def saved():
    return json.loads((smoke.APP / "looks.json").read_text())


def layers():
    """Those of the profile that is chosen, as they are saved."""
    data = saved()
    return next(look for look in data["looks"] if look["name"] == data["showing"]["look"])["layers"]


def part(w, letter):
    return w.view.rootContext().contextProperty(letter)


def named(w, start_, rest=""):
    return next(text for text, *_ in w.controls() if text.startswith(start_) and rest in text)


def begin(w, field, text):
    """Type into a field and leave it there, without Return."""
    w.click(field, .3)
    w.test.keyClick(w.view, w.core.Qt.Key_A, w.core.Qt.ControlModifier)
    for letter in text:
        w.test.keyClick(w.view, letter)
    w.spin(.1)


def arranged():
    w, _ = start()
    table, room = part(w, "K"), part(w, "R")
    w.click("Room", seconds=1.5)
    room.setNumber("width", "500")

    def desks():
        return [(one["desk"], one["size"][0]) for one in next(iter(saved()["rooms"]["rooms"].values()))["things"] if one["kind"] == "desk"]
    w.click("Desk", seconds=.8)
    w.click("Rename")
    w.write("Name of the arrangement", "Work")
    check("rename", list(saved()["desk"]["arrangements"]) == ["Work"] and desks() == [("Work", 1600)], f"{list(saved()['desk']['arrangements'])}, in the room {desks()}, {w.bridge.message!r}")
    old = saved()["desk"]["current"]
    w.click("Copy")
    copied, new = desks(), saved()["desk"]["current"]
    w.write("Width of the desk in cm", "180")
    wide = desks()
    w.click("Room", seconds=1.5)
    w.shot("arranged")
    seen = [t["size"][0] for t in room.property("things")]
    table.choose(old)
    check("copy", new != old and copied == [(new, 1600)] and wide == [(new, 1800)] and seen == [1800] and desks() == [(old, 1600)], f"{new}: {copied}, {wide}, in the picture {seen}; {old}: {desks()}")
    room.add("desk")
    table.choose(new)
    before = desks()
    room.add("desk")
    both = desks()
    table.choose(old)
    check("second", sorted(both) == sorted([*before, (new, 1800)]) and desks() == both, f"{both}, then {desks()}")
    table.choose(new)
    table.deleteArrangement()
    left = desks()
    w.bridge.undo()
    check("delete", len(left) == 3 and {name for name, _ in left} == {old} and desks() == both, f"{left}, and one Undo {desks()}")
    for _ in range(20):
        if w.bridge.undoText.startswith("Rename"):
            break
        w.bridge.undo()
    w.bridge.undo()
    check("undo", desks() == [("My desk", 1600)] and list(saved()["desk"]["arrangements"]) == ["My desk"], f"{desks()}")
    w.quiet()


def escape():
    w, _ = start()
    w.click("Room", seconds=1.5)
    room = part(w, "R")
    room.add("chair")
    chair = room.property("choice")
    w.bridge.setBrightness(60, "")

    def place():
        return next((one["x"], one["y"]) for one in room.property("things") if one["id"] == chair)

    def held(dx):
        room.grab(chair, *before, 0.)
        room.drag(before[0] + dx, before[1], 3000., 0., 0., -1., 0.)
        w.spin(.2)
        there = place()
        w.key("Escape")
        w.spin(.2)
        return there
    before = place()
    held(0)
    check("still", saved()["app"]["brightness"] == 60 and place() == before, f"brightness {saved()['app']['brightness']}, {w.bridge.message!r}")
    w.bridge.setBrightness(50, "")
    there = held(500)
    check("back", there != before and place() == before and saved()["app"]["brightness"] == 50, f"{before} to {there} and {place()}, brightness {saved()['app']['brightness']}")
    count = len(room.property("things"))
    room.bring("plant")
    more = len(room.property("things"))
    w.key("Escape")
    w.spin(.2)
    check("new", more == count + 1 and len(room.property("things")) == count and saved()["app"]["brightness"] == 50, f"{count}, {more}, {len(room.property('things'))} things")
    w.quiet()


def later():
    w, _ = start()
    w.click("Room", seconds=1.5)
    w.click("Desk", seconds=.6)
    from v4.window import app
    view, other = app.window()
    other.live_devices, other.scene_now = w.bridge.live_devices, w.bridge.scene_now
    other.frame = w.bridge.frame  # its clock does not run here, so the service has not told it what is lit
    other._scene()
    other.changed.emit()
    first, second = (part(w, "K"), part(w, "R")), (view.rootContext().contextProperty("K"), view.rootContext().contextProperty("R"))
    first[1].enter()
    second[1].enter()

    def spots():
        return {e["id"]: e["x"] for e in saved()["desk"]["arrangements"]["My desk"]["devices"]}

    def move(table, id, by):
        table.select([id], "only")
        table.grab()
        table.drag(by, 0, 0)
        table.drop()
    move(first[0], KEYBOARD, 30)
    one = spots()
    move(second[0], PAD, 40)
    both = spots()
    other.undo()
    check("desk", len(both) == 2 and spots() == one, f"{one}, then {both}, one Undo {spots()}")
    first[1].add("chair")
    first[1].add("sofa")

    def things():
        return {t["name"]: t["x"] for t in next(iter(saved()["rooms"]["rooms"].values()))["things"]}

    def shift(room, name):
        room.select(next(t["id"] for t in room.property("things") if t["name"] == name))
        room.nudge(50, 0, 0)
    start_ = things()
    shift(first[1], "Chair")
    one = things()
    other.changed.emit()
    other.store.refresh()
    other.changed.emit()
    shift(second[1], "Sofa")
    both = things()
    other.undo()
    check("room", start_ != one != both and things() == one, f"{one}, then {both}, one Undo {things()}")
    w.quiet()


def test():
    w, lights = start()
    white = lambda seconds: w.spin(seconds, lambda: lights.all("keyboard", (255, 255, 255)))
    w.click("Desk", seconds=.6)
    w.click("In the list: BlackWidow V4", seconds=.4)
    w.click("Turn the lights off", seconds=.4)
    w.spin(10, lambda: w.bridge.frame and w.bridge.frame["status"] == "Released")
    w.click("Test")
    said = w.bridge.message
    w.spin(1)
    w.click("Turn the lights on")
    blinks = white(4)
    check("off", said and "blinks" not in said and not blinks, f"{said!r}, and white once they are on again: {blinks}")
    held = w.bridge._lit
    w.bridge._lit = lambda: {**held(), KEYBOARD: {**held()[KEYBOARD], "steady": True}}
    w.click("Test")
    check("wears", w.bridge.message and "blinks" not in w.bridge.message, f"{w.bridge.message!r}")
    w.bridge._lit = held
    w.click("Test")
    check("on", white(4) and "blinks white" in w.bridge.message, f"{w.bridge.message!r}")
    w.quiet()


def waves():
    w, _ = start()
    w.click("Desk", seconds=.6)
    for id in (KEYBOARD, PAD):
        w.bridge.setMode(id, "own")
    w.spin(.3)
    w.click("Add waves", seconds=.5)
    w.shot("waves")
    shown = {look["name"] for look, *_ in w.bridge._shown().values()}
    wet = {look["name"] for look in saved()["looks"] if look["name"] in shown and any(layer["pattern"] == "water" for layer in look["layers"])}
    there = [text for text, *_ in w.controls() if text.startswith("Add waves")]
    check("own", wet and not there, f"the devices show {sorted(shown)}, water in {sorted(wet)}, {w.bridge.undoText!r}, the button is there: {bool(there)}")
    w.quiet()


def lamps():
    w, _ = start()
    for id in (KEYBOARD, PAD):
        w.bridge.rename(id, "Lamp")
    w.click("Room", seconds=1.5)
    room = part(w, "R")
    room.add("bulb")
    options, chosen = room.property("lights"), []
    for name in options[1:]:
        room.setLight(name)
        chosen.append((next(t.get("device") for t in next(iter(saved()["rooms"]["rooms"].values()))["things"] if t["kind"] == "bulb"), room.property("one")["device"]))
    check("same", len(set(options)) == 3 and [id for id, _ in chosen] == [d.id for d in room.devices] and [name for _, name in chosen] == options[1:], f"{options}: {chosen}")
    w.quiet()


def typed():
    w, _ = start()
    w.click("All profiles, and ready-made ones", seconds=.8)
    begin(w, "Name of the profile", "Mine")
    w.click("Ember", seconds=.5)
    w.click("Favorite")  # takes the keyboard from the field
    names = [look["name"] for look in saved()["looks"]]
    check("profile", {"Mine", "Ember"} <= set(names) and "Ice Blue" not in names, f"{names}, {w.bridge.message!r}")
    w.click("Desk", seconds=.8)
    w.click("In the list: BlackWidow V4")
    begin(w, "To the right in cm", "5")
    r = w.rect("Goliathus Extended Chroma")
    w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(r.right() - 20, r.center().y()))
    w.spin(.4)
    places = {e["id"]: e["x"] for e in saved()["desk"]["arrangements"]["My desk"]["devices"]}
    check("number", part(w, "K").property("ids") == [PAD] and places == {KEYBOARD: 50}, f"chosen {part(w, 'K').property('ids')}, saved places {places}")
    w.key("Escape")
    begin(w, "Width of the desk in cm", "150")
    w.click("mm")
    w.click("Snap")
    wide = saved()["desk"]["arrangements"]["My desk"]["width"]
    check("unit", wide == 1500, f"{wide} mm, {w.bridge.message!r}")
    w.click("In the list: BlackWidow V4", seconds=.4)
    begin(w, "To the right in mm", "777")
    w.key("Escape")
    w.key("Tab")
    w.spin(.3)
    places, chosen = {e["id"]: e["x"] for e in saved()["desk"]["arrangements"]["My desk"]["devices"]}, part(w, "K").property("ids")
    check("back", places == {KEYBOARD: 50} and chosen == [KEYBOARD], f"{places}, chosen {chosen}")
    choose("Ember")
    w.click("Gear", seconds=.5)
    w.click(named(w, "Open ", "BlackWidow"), seconds=.8)
    colors = []
    for text, leave in (("00FF00", lambda: w.click("Color 1")), ("FF0000", lambda: w.key("Escape"))):
        w.click("Color 1", seconds=.4)
        begin(w, "Color as a number", text)
        leave()
        w.spin(.4)
        colors.append(layers()[0]["colors"][0])
    check("color", colors == [0x00FF00, 0x00FF00], f"{colors}")
    w.quiet()


def grips():
    w, _ = start("Ember")
    w.click(named(w, "Open ", "BlackWidow"), seconds=.8)
    colors = lambda: layers()[0].get("colors")

    def pick(number, across):
        w.click(f"Color {number}", seconds=.4)
        r = w.rect("Color as a number")
        w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(round(r.x() + across * 212), r.y() - 60))
        w.spin(.2)
        w.key("Escape")
        w.spin(.2)
        return colors()
    before, first, second = colors(), pick(1, .3), pick(2, .7)
    w.click(f"Undo: {w.bridge.undoText}")
    check("picked", before != first != second and colors() == first, f"{before}, {first}, {second}, one Undo {colors()}")
    w.click("All gear", seconds=.5)
    speed = lambda: saved()["change"]["speed"]
    values = [speed()]
    for across in (.3, .8):
        w.click("Settings", seconds=.6)
        w.click("Lights", seconds=.4)
        w.click("Speed over the desk", across)
        values.append(speed())
        w.click("All gear", seconds=.5)
    w.click(f"Undo: {w.bridge.undoText}")
    check("visits", len(set(values)) == 3 and speed() == values[1], f"{values}, one Undo {speed()}")
    w.quiet()


def hidden():
    w, _ = start("Ember")
    w.click(named(w, "Open ", "BlackWidow"), seconds=.8)
    [face for text, _, _, face in w.controls() if text == "One color"][-1].object().forceActiveFocus(w.core.Qt.TabFocusReason)  # colors stand below what is made for keys
    w.spin(.1)
    w.click("One color", last=True, seconds=.4)  # all lights of a device are chosen when its page opens
    number = w.bridge.chosen["id"]
    layer = lambda: next(l for l in layers() if l["id"] == number)
    w.bridge.setOpacity(0., "")
    w.bridge.toggleLayer(number)
    w.spin(.3)
    before = layer()

    def seen(does):
        does()
        w.spin(.3)
        now = layer()
        w.click(f"Undo: {w.bridge.undoText}", seconds=.3)
        return now
    color = seen(lambda: w.bridge.setColors(["#00FF00"], ""))
    check("color", before["opacity"] == 0 and before["on"] is False and color.get("on", True) and color.get("opacity", 1.) == 1 and color["colors"] == [0xFF00] and layer() == before,
          f"{before}, then {color}, one Undo {layer()}")
    w.focus("Cycle")  # what is made for keys stands above it, so it may be out of sight
    effect = seen(lambda: w.click("Cycle", seconds=.4))
    check("effect", effect.get("on", True) and effect.get("opacity", 1.) == 1 and effect["pattern"] == "cycle" and layer() == before, f"{effect}, one Undo {layer()}")
    w.quiet()


def undone():
    w, _ = start()
    w.bridge.setBrightness(80, "")
    data = saved()
    (smoke.APP / "looks.json").write_text(json.dumps({**data, "app": {**data["app"], "brightness": 33}}))
    w.spin(.4)
    w.click(f"Undo: {w.bridge.undoText}", seconds=.4)
    check("says", "nothing to go back to" in w.bridge.message, f"brightness {saved()['app']['brightness']}, the window says {w.bridge.message!r}")
    w.quiet()


def elsewhere():
    w, _ = start()
    w.click(named(w, "Open ", "BlackWidow"), seconds=.8)

    def listed():
        return [layer["id"] for role in w.bridge.page["roles"].values() for layer in role]
    w.click("W A S D", seconds=.3)
    w.focus("Drift")  # what is made for keys and the wonders stand above it
    w.click("Drift", seconds=.4)
    put = w.bridge.chosen["id"]
    choose("Ember")
    w.spin(1)
    w.shot("elsewhere")
    check("settings", put > 0 and w.bridge.chosen["id"] in listed(), f"settings of {w.bridge.chosen['id']}, listed {listed()}")
    choose("Ice Blue")
    w.spin(1)
    w.bridge.chooseLayer(put)
    w.bridge.undo()  # the choice of Ice Blue, of Ember, and then the effect is the last step
    w.bridge.undo()
    w.spin(.3)
    w.bridge.chooseLayer(put)
    w.click(f"Undo: {w.bridge.undoText}", seconds=.4)
    w.shot("elsewhere-undone")
    check("undo", put > 0 and w.bridge.chosen["id"] in listed(), f"settings of {w.bridge.chosen['id']}, listed {listed()}")
    w.quiet()


def dark():
    w, _ = start()
    w.click("Turn the lights off", seconds=.5)
    w.spin(10, lambda: w.bridge.frame and w.bridge.frame["status"] == "Released")
    w.click(named(w, "Open ", "BlackWidow"), seconds=.8)
    w.shot("dark")
    listed = lambda: [layer["label"] for role in w.bridge.page["roles"].values() for layer in role]
    before = len(layers())
    check("lists", len(listed()) == before, f"{listed()} of {before} in the profile")
    w.focus("Drift")
    for _ in range(3):
        w.click("Drift", seconds=.4)
    w.shot("dark-put")
    check("put", len(layers()) <= before + 1, f"{before} before, {[layer['pattern'] for layer in layers()]} now, the page lists {listed()}, {w.bridge.message!r}")
    w.bridge.togglePower()
    w.bridge.setMode(KEYBOARD, "own")
    w.bridge.togglePower()
    w.click("All gear", seconds=.5)
    w.click(named(w, "Open ", "BlackWidow"), seconds=.8)
    before = {look["name"]: look for look in saved()["looks"]}
    w.focus("Cycle")
    w.click("Cycle", seconds=.4)
    changed = [look["name"] for look in saved()["looks"] if look != before[look["name"]]]
    check("own", changed == [saved()["devices"][KEYBOARD]["look"]], f"the profile of the keyboard is {saved()['devices'][KEYBOARD]['look']!r}, changed {changed}")
    w.quiet()


def keyboard():
    w, _ = start()
    names = {profile["name"] for profile in w.bridge.profiles}

    def goes(opener, wanted):
        """What has the keyboard after the list was opened."""
        found = w.reach(opener)
        w.key("Space")
        w.spin(.3)
        seen = []
        for key in ("", "Down", "Tab", "Tab", "Tab"):
            if key:
                w.key(key)
            if key == "Down":
                w.spin(.3)
                item = w.view.activeFocusItem()
                left = item.mapToScene(w.core.QPointF(0, item.height() / 2))
                edge = w.view.grabWindow().pixelColor(round(left.x()), round(left.y())).getRgb()[:3]
                w.shot("keyboard-" + opener.split()[0].lower() + ("-choice" if "choice" in opener else ""))
            seen += [text for text, _, _, face in w.controls() if face.state().focused and text]
        w.key("Escape")
        w.spin(.2)
        lamp = max(abs(a - b) for a, b in zip(edge, (0xff, 0xdf, 0x9e))) < 40
        return found and lamp and bool(set(seen) & wanted), f"{seen}, a frame of {edge}"
    good, seen = goes("Profile Ice Blue", names)
    check("profiles", good, f"{seen}")
    w.click("Desk", seconds=.6)
    w.click("In the list: BlackWidow V4", seconds=.4)
    good, seen = goes("Profile of the choice: Ice Blue", names)
    check("choice", good, f"{seen}")
    w.click("Gear", seconds=.5)
    w.click(named(w, "Open ", "BlackWidow"), seconds=.8)
    good, seen = goes("Color 1", {"Color as a number"})
    check("color", good, f"{seen}")
    there = w.reach("One color, On 2 devices")
    w.key("Tab")
    held = [text for text, _, _, face in w.controls() if face.state().focused and text]
    w.shot("keyboard-remove")
    w.key("Space")
    w.spin(.4)
    left = [len(w.bridge._layers(id)) for id in (KEYBOARD, PAD)]
    check("remove", there and held == ["Remove One color"] and left == [0, 1] and len(layers()) == 1, f"on {held}, then {left} effects on the keyboard and the mousepad")
    w.quiet()


def halfway():
    w, _ = start()
    w.click("Desk", seconds=.8)
    r = w.rect("BlackWidow V4")
    table = part(w, "K")
    place = lambda: next(round(one["x"]) for one in table.property("things") if one["id"] == KEYBOARD)
    points = [w.core.QPoint(r.x() + 30 + 12 * i, r.center().y()) for i in range(8)]
    before = place()
    w.test.mousePress(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, points[0])
    for point in points:
        w.test.mouseMove(w.view, point)
        w.spin(.05)
    there = place()
    w.key("Escape")
    w.spin(.2)
    w.test.mouseRelease(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, points[-1])
    w.spin(.3)
    check("back", there != before and place() == before, f"at {before}, dragged to {there}, after Escape {place()}, {w.bridge.undoText!r}")
    w.quiet()


def strip():
    w, entry, pixel, shown, _, _, _ = wc.strip_window()
    table = part(w, "K")
    wc.lay_strip(w, 900)

    def dropped(a, b):
        """The strip while it is held and after Escape, and whether the step to undo is the one before."""
        was, text = entry(), w.bridge.undoText
        points = [w.core.QPoint(round(a[0] + (b[0] - a[0]) * i / 12), round(a[1] + (b[1] - a[1]) * i / 12)) for i in range(13)]
        w.test.mousePress(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, points[0])
        for point in points:
            w.test.mouseMove(w.view, point)
            w.spin(.04)
        w.spin(.2)
        held = entry()
        w.key("Escape")
        w.spin(.2)
        for by in (15, 30):
            w.test.mouseMove(w.view, points[-1] + w.core.QPoint(by, 0))
            w.spin(.1)
        w.test.mouseRelease(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, points[-1] + w.core.QPoint(30, 0))
        w.spin(.3)
        return held != was and entry() == was and w.bridge.undoText == text, f"moved {held != was}, back {entry() == was}, {text!r} and {w.bridge.undoText!r}"

    check("start", *dropped(shown("Start of the strip"), pixel(-200, 415)))
    assert w.reach("Start") and w.reach("End")  # the page scrolls to the list
    rows = [w.rect(f"{name} corner") for name in ("Back right", "Front left")]
    check("row", *dropped((rows[0].x() + 90, rows[0].center().y()), (rows[0].x() + 90, rows[1].y() + 8)))
    x, y = pixel(-565, -100)
    w.drag([(x + 10 * i, y) for i in range(11)])
    thing = next(t for t in table.property("things") if "banlanx" in t["id"])
    angle, (u, v) = math.radians(thing["angle"]), thing["line"][1]
    corner = pixel(thing["x"] + u * math.cos(angle) - v * math.sin(angle), thing["y"] + u * math.sin(angle) + v * math.cos(angle))
    w.shot("strip-corner")
    check("corner", *dropped(corner, (corner[0] + 60, corner[1] + 40)))
    w.click(f"Undo: {w.bridge.undoText}")
    w.click("Gear", seconds=.6)
    w.click("Open SP548E", seconds=.8)
    good, said = dropped(shown("End of the strip"), pixel(-300, 415))
    stays = bool(w.bridge.device)
    w.key("Escape")
    check("page", good and stays and not w.bridge.device, f"{said}, the page stays open {stays}, then {bool(w.bridge.device)}")
    w.quiet()


def walls():
    w, *_ = wc.strip_window()
    from v4.core import desk, looks, scene
    table = part(w, "K")
    names = ["left wall", "wall behind it", "right wall", "wall behind you"]

    def stand(x, y, angle):
        w.bridge._edit("test", lambda data: data.update(rooms={"current": "R", "rooms": {"R": {"width": 4000, "depth": 3500, "things": [
            {"id": "d", "kind": "desk", "desk": "My desk", "x": x, "y": y, "angle": angle}]}}}))
        w.spin(.4)
    stand(0, -1300, 0)
    w.click("Desk", seconds=.6)
    w.click("Lights in the room", seconds=.4)
    said = {name: next((text for text, *_ in w.controls() if text.startswith(f"From the desk to the {name}")), "") for name in names}
    typed = [name for name in names if any(role == w.gui.QAccessible.EditableText and text.startswith(f"From the desk to the {name}") for text, role, *_ in w.controls())]
    heard = [text for text, *_ in w.controls() if "walls are those" in text]
    w.shot("walls")
    check("numbers", [text.split(", ")[-1] for text in said.values()] == ["120 cm", "5 cm", "120 cm", "265 cm"] and not typed and heard, f"{list(said.values())}, to type {typed}, {heard}")
    go = [text for text, *_ in w.controls() if text == "Change the walls in Room"]
    if go:
        w.click(go[0], seconds=1)
    check("way", w.view.rootObject().property("place") == "room", f"the page {w.view.rootObject().property('place')}")

    def lie(name):
        w.click("Desk", seconds=.6)
        w.click("In the list: SP548E", seconds=.4)
        w.place(name)
        w.key("Escape")
        w.spin(.3)

    def shows():
        return table.property("space")["room"]
    lie("Around the room")
    w.click("Lights in the room", seconds=.4)
    heard = [text for text, *_ in w.controls() if "SP548E lies along the walls" in text]
    w.shot("walls-on")
    check("on", shows() and heard, f"on {shows()}, {heard}, {w.bridge.message!r}")
    lie("Around the desk")
    w.click("Lights in the room", seconds=.4)
    check("off", not shows(), f"on {shows()}, {w.bridge.message!r}")

    w.click("Lights in the room", seconds=.4)
    lie("Around the room")
    stand(300, -200, 30)
    w.click("With the walls", seconds=.4)
    w.shot("walls-aslant")
    items = [w.view.contentItem()]
    for item in items:
        items.extend(item.childItems())
    drawn, board = (next(item for item in items if item.objectName() == name) for name in ("walls from above", "desk from above"))
    scale, middle, thick = board.width() / 1600, board.mapToScene(w.core.QPointF(board.width() / 2, board.height() / 2)), 4

    def spot(x, y):
        at = drawn.mapToScene(w.core.QPointF(x, y))
        return (at.x() - middle.x()) / scale, (at.y() - middle.y()) / scale
    right, front = drawn.width() - thick, drawn.height() - thick
    corners = [spot(thick, thick), spot(right, thick), spot(right, front), spot(thick, front)]
    off = math.dist(corners[2], (2447.24, 838.75))
    strip_ = next(id for id in w.bridge.devices if "banlanx" in id)
    made, place = desk.places(w.bridge.store.data["desk"], w.bridge.live_devices)[strip_]  # what the engine gets
    lies = [min(abs((d[0] - c[0]) * (y - c[1]) - (d[1] - c[1]) * (x - c[0])) / math.dist(c, d) for c, d in zip(corners, corners[1:] + corners[:1]))
            for _, light in scene.on_desk(made, place) for x, y in light]
    check("aslant", off < 1.5 / scale and len(lies) > 50 and all(abs(far - 5) < 1.5 / scale for far in lies),
          f"the corner {off:.1f} mm off, a pixel is {1 / scale:.1f} mm, {len(lies)} lights {min(lies):.1f} to {max(lies):.1f} mm from the drawn walls")

    box = scene.Device("t:box", "Box", "other", 100, 100, 1, 1, (scene.Led(0, 0, ((50., 50.),)),))
    put = desk.settle(w.bridge.store.data["desk"]["arrangements"]["My desk"], box, 2400, 800, -30)
    again = json.loads(json.dumps(w.bridge.store.data))
    again["desk"]["arrangements"]["My desk"]["devices"].append({"id": "t:box", "x": 2350, "y": 800, "angle": 330, "on": True})
    kept = looks.clean(again)[0]["desk"]["arrangements"]["My desk"]["devices"][-1]
    check("inside", math.dist((put["x"], put["y"]), (2375.35, 814.24)) < .1 and (kept["x"], kept["y"]) == (2350, 800),
          f"at {put['x']:.1f}, {put['y']:.1f}; after reading at {kept['x']:.1f}, {kept['y']:.1f}")
    w.quiet()


def again():
    from support import fake_serial, serial_strips
    folder = smoke.TMP / "ports"
    wc.Bytes()
    wc.display()
    sys.path.insert(0, str(smoke.APP))
    from v4.core import ipc
    live = ipc.Live()
    script = smoke.HERE / "tests/support/fake_serial.py"
    w = None

    def begin_service():
        service = smoke.spawn(sys.executable, script, smoke.APP, folder)
        begun = time.monotonic()
        while time.monotonic() < begun + 15 and (live.read() or {"stamp": 0})["stamp"] < begun:
            time.sleep(.1)
        assert service.poll() is None, "another service was there first, so this one ended"
        return service
    folder.mkdir()
    for name in ("by-id", "by-path", "tty"):
        (folder / name).mkdir()
    board = fake_serial.Plugged(folder, serial_strips.Adalight(60))
    service = begin_service()
    choose("Ice Blue")
    w = wc.Window()
    from v4.devices.backends import serial as driver
    fake_serial.ports(driver, folder)
    path = smoke.APP / "looks.json"

    def strips():
        return json.loads(path.read_text())["lights"]["serial"]["strips"]

    def without_port():
        data = json.loads(path.read_text())
        data.pop("showing", None), data.pop("revision"), [strip.pop("port") for strip in data["lights"]["serial"]["strips"]]
        return data

    def words():
        return [text for text, *_ in w.controls()]

    def lit(name="Shelf"):
        return any(light["name"] == name and light["state"] == "Lit" for light in ((w.bridge.frame or {}).get("lights") or {}).values())

    def restart(busy=False, **where):
        nonlocal board, service
        service.terminate()
        service.wait(15)
        board.unplug()
        board = fake_serial.Plugged(folder, serial_strips.Adalight(60), **where)
        if busy:
            fcntl.flock(board.near, fcntl.LOCK_EX)
        service = begin_service()
        w.spin(8, lambda: w.bridge.frame and w.bridge.frame["ready"] and not lit())
        w.spin(4)

    def pick(old):
        """Choose the port that is there, in the list `old`."""
        w.click(f"{old}: Choose the port" if old == "Port" else f"{old}: Choose its port again")
        w.click(board.name)
    w.click("Add lights", seconds=.5)
    w.click("Strip on a serial port", seconds=.4)
    pick("Port")
    w.write("Name", "Shelf")
    w.click("Set it up")
    w.describe()
    shown = w.spin(15, lit)
    w.click("Desk", seconds=.8)
    w.click("In the list: Shelf", seconds=.4)
    w.write("Start, distance from the corner in cm", "45")
    w.click("On its own", seconds=.3)
    w.click("Profile of the choice: " + next(text for text in words() if text.startswith("Profile of the choice: ")).partition(": ")[2])
    w.click("Ember", seconds=.6)
    first, kept = strips(), without_port()
    placed = [e for e in kept["desk"]["arrangements"]["My desk"]["devices"] if e["id"].startswith("serial:") and (e.get("run") or {}).get("start") == ["back left", 450]]
    before = shown and len(placed) == 1 and any("Ember" in str(one) for one in kept["devices"].values())

    restart(place="1-4")
    w.click("Gear", seconds=.6)
    quiet, card = bytes(board.raw), [item.property("text") for item in wc.texts(w.view.contentItem()) if item.property("text")]
    w.shot("again-gear")
    way = [text for text in words() if text == "Choose its port"]
    if way:
        w.click(way[0], seconds=.6)
    w.shot("again-page")
    here = any(text == "Port of Shelf: Choose its port again" for text in words())
    check("asks", before and not quiet and "Shelf" in card and any("again" in text for text in card) and here,
          f"set up {before}, {len(quiet)} bytes to the board, on Gear {[text for text in card if 'Shelf' in text or 'again' in text]}, {way}, chosen there {here}")
    if not here:
        w.click("Add lights", seconds=.5)
        w.click("Strip on a serial port", seconds=.4)
    if here:
        pick("Port of Shelf")
    else:  # as it was before: a second one
        pick("Port")
        w.write("Name", "Shelf")
        w.click("Set it up")
        w.describe()
    back = w.spin(15, lit)
    w.spin(1)
    colors = {tuple(color) for _, frame in board.strip.frames[-5:] for color in frame}
    now = strips()
    ember = bool(colors) and all(r >= g >= b for r, g, b in colors) and any(r > 40 for r, g, b in colors)  # nobody said what feeds it: 400 mA less 60 for the chips is 24 of 255 for each color on average, and all of it in red would be 72
    check("one", back and len(now) == 1 and now[0]["port"] != first[0]["port"] and without_port() == kept and ember,
          f"lit {back}, {len(now)} strips, all but the port as before {without_port() == kept}, colors {sorted(colors)[-2:]}")
    w.shot("again-lit")

    # An entry of an earlier version: its id came from the socket, and on the desk and in "devices" that is its name
    old = driver.ident(board.links[1])
    text = json.dumps(w.bridge.store.data).replace(next(e["id"] for e in placed), old)
    made = json.loads(text)
    [strip.pop(key, None) for strip in made["lights"]["serial"]["strips"] for key in ("id", "numbered")]
    w.bridge._edit("test", lambda data: (data.clear(), data.update(made)))
    works = w.spin(15, lit)
    restart(place="1-4")
    kept = without_port()
    w.click("Gear", seconds=.6)
    if "Choose its port" in words():
        w.click("Choose its port", seconds=.6)
        pick("Port of Shelf")
    back, now = w.spin(15, lit), strips()
    found = without_port()
    [strip.pop(key, None) for strip in found["lights"]["serial"]["strips"] for key in ("id", "numbered")]
    check("older", works and back and len(now) == 1 and now[0].get("id") == old and found == kept, f"lit before {works}, lit again {back}, id kept {now[0].get('id') == old}, the rest as before {found == kept}")

    w.click("Remove Shelf", seconds=.4)
    restart(number="SERIALNUMBER123", place="1-2")
    w.click("Strip on a serial port", seconds=.4)
    offered = {}
    for name in ("Skydimo", "AWA", "Adalight"):
        w.click(name)
        offered[name] = any("Wait until it says" in text for text in words())
    w.click("Wait until it says that it is a light strip")
    pick("Port")
    w.write("Name", "Shelf")
    w.click("Set it up")
    w.describe()
    greets, back = strips()[0].get("greets"), w.spin(15, lit)
    w.shot("again-greets")
    w.click("Shelf: Wait until it says that it is a light strip")
    check("greets", offered == {"Skydimo": False, "AWA": False, "Adalight": True} and greets is True and back and not strips()[0].get("greets"),
          f"{offered}, saved {greets}, lit {back}, then {strips()[0].get('greets')}")
    restart(number="SERIALNUMBER123", place="1-2", busy=True)
    w.click("Gear", seconds=.6)
    card = next((d for d in w.bridge.devicesFound if d["name"] == "Shelf"), {})
    seen = [item.property("text") for item in wc.texts(w.view.contentItem()) if "serial port" in (item.property("text") or "").lower()]
    w.shot("again-busy")
    check("busy", card.get("note") == "Another program uses its serial port" and card["note"] in seen and not board.raw and "Choose its port" not in words(), f"{card.get('note')!r}, {seen}")
    board.unplug()
    board = fake_serial.Plugged(folder, serial_strips.Adalight(60), place="1-3")
    w.spin(6)
    w.click("Gear", seconds=.6)
    asked = [text for text in words() if "again" in text and "Shelf" in text]
    check("alone", not asked and not board.raw, f"{asked}, {len(board.raw)} bytes to the other device")
    w.quiet()


def setup():
    w, _ = start()
    from v4.system import setup as jobs
    w.bridge._fix = lambda: "access"
    looks = {}
    for worked, before in ((False, False), (True, True)):
        jobs.run = lambda jobs_, *more, worked=worked: (worked, "Setup worked" if worked else "Setup did not work")
        w.bridge.say("The message before", trouble=before)
        w.bridge.fix()
        w.spin(5, lambda: w.bridge.message.startswith("Setup"))
        looks[worked] = w.bridge.message, w.bridge.messageIsTrouble
    check("failed", looks[False] == ("Setup did not work", True), f"{looks[False]}")
    check("worked", looks[True] == ("Setup worked", False), f"{looks[True]}")
    w.quiet()


def wishes():
    w, _ = start()
    w.click("Room", seconds=2)
    room, table = part(w, "R"), part(w, "K")
    room.wishFor("back", "#ff0000")
    table.addWaves()
    before = [layer["pattern"] for layer in layers()]
    room.wishFor("left", "#0000ff")
    after = [layer["pattern"] for layer in layers()]
    check("kept", before.count("water") == 1 and after[-1] == "water" and "sync" in after, f"{before}, then {after}, {w.bridge.message!r}")
    table.select([PAD], "only")
    table.setOn(False)
    w.spin(1)
    room.wishFor("back", "#ff0000")
    used = {one["device"] for layer in layers() if layer["pattern"] == "sync" for one in layer.get("lights", ())}
    check("dark", used == {KEYBOARD}, f"used {used}")
    table.setOn(True)
    w.spin(1)
    says = lambda: room.property("wishes")["text"].startswith("Match ")
    room.wishFor("back", "#ff0000")
    w.spin(.3)
    first = says()
    table.select([KEYBOARD, PAD], "only")
    table.setColor("#00ff00", "")
    w.spin(.3)
    by_hand = says()
    w.bridge.undo()
    w.spin(.3)
    undone = says()
    table.select([PAD], "only")
    table.setNumber("x", "30")
    w.spin(.3)
    w.shot("wishes")
    check("stale", (first, by_hand, undone, says()) == (True, False, True, False), f"at first {first}, colored by hand {by_hand}, undone {undone}, moved {says()}: {room.property('wishes')['text']!r}")
    w.quiet()


def measured():
    wc.Bytes()
    wc.display()
    choose("Ice Blue")
    w = wc.Window()
    from v4.core import calibration as cal
    mouse, read, now = "04d9:a31c", w.bridge.live.read, [time.monotonic() - 900]
    told = {"effect": "0301ff", "since": 100., "number": "12"}
    light = {"name": "Test mouse", "kind": "mouse", "by": "msi_mouse", "state": "Lit", "fps": 2, "map": "", "proof": "", "effect": "rainbow", "clock": told, "steady": True}
    there = [True]

    def feed(*_):
        frame = read()
        if frame and there[0]:
            frame["lights"][mouse] = json.loads(json.dumps(light))
        return frame
    w.bridge.live.read = feed
    w.spin(1)
    M = part(w, "M")

    def begun():
        M.start(f"round/{mouse}")
        M.running[1].time = lambda: now[0]

    def taps(many):
        for _ in range(many):
            now[0] += 11.07
            M.tap()
            w.spin(.05)

    def rounds():
        found = cal.load().get(mouse, {}).get("constants", {}).get("round")
        return found and found["value"]

    def asks():
        return any(text.startswith("Press when it is at its most") for text, *_ in w.controls())
    w.click("Calibration", seconds=1.5)
    begun()
    M.stop()
    w.spin(.3)
    check("nothing", M.property("undoText") == "" and rounds() is None, f"{M.property('undoText')!r}, {w.bridge.message!r}")
    begun()
    taps(5)
    told.update(number="13", since=500.)
    now[0] += 1.5
    w.spin(1.5)
    said = w.bridge.message
    taps(5)
    w.spin(.3)
    w.shot("measured-anew")
    check("anew", not asks() and said and (rounds() is None or abs(rounds() - 11.07) < .05), f"saved {rounds()}, asks for more {asks()}, {said!r}")
    M.stop()
    begun()
    taps(3)
    w.spin(.3)
    before = asks()
    there[0] = False
    w.bridge.say("")
    w.spin(5)
    w.shot("measured-gone")
    check("gone", before and not asks() and w.bridge.message, f"asks for taps before {before}, after {asks()}, {w.bridge.message!r}")
    there[0] = True
    w.spin(1.5)
    M.stop()
    begun()
    taps(40)
    w.spin(.3)
    done = M.property("session")["done"]
    there[0] = False
    w.bridge.say("")
    w.spin(2)
    w.click("Again", seconds=.4)
    session = M.property("session")
    w.shot("measured-again")
    there[0] = True
    check("again", done and (w.bridge.message or session["trouble"]), f"done {done}, {w.bridge.message!r}, {session.get('trouble')!r}")
    M.stop()
    M.start(f"delay/{KEYBOARD}")
    w.spin(.3)
    before = M.property("session").get("kind")
    w.bridge.say("")
    w.bridge.togglePower()
    w.spin(5)
    w.shot("measured-off")
    check("off", before == "slider" and not M.property("session")["id"] and w.bridge.message, f"{before}, then {M.property('session')['id']!r}, {w.bridge.message!r}")
    M.stop()
    w.bridge.togglePower()
    w.spin(3)
    part(w, "R").add("plant")
    lumens = lambda: next(iter(saved()["rooms"]["rooms"].values()))["lumens"].get(KEYBOARD)
    before = lumens()
    M.start(f"candela/{KEYBOARD}")
    M.answerNumbers({"lux": "3", "cm": "50", "dark": "0"})
    w.spin(.3)
    measured_, text = lumens(), M.property("undoText")
    M.stop()
    M.undo()
    w.spin(.3)
    check("back", text and measured_ not in (None, before) and lumens() == before and not cal.load().get(KEYBOARD), f"{before} lm, measured {measured_}, after {text!r} {lumens()}, {cal.load().get(KEYBOARD)}")
    w.quiet()


def shorter():
    w, *_ = wc.strip_window(None, "pieces")
    errors, table = [], part(w, "K")
    sys.excepthook = lambda kind, error, trace: (errors.append(repr(error)), __import__("traceback").print_exception(kind, error, trace))
    w.spin(15, lambda: any("banlanx" in d.id for d in w.bridge.live_devices))
    id = next(d.id for d in w.bridge.live_devices if "banlanx" in d.id)
    many = lambda: len(w.bridge.devices[id].leds) if id in w.bridge.devices else 0
    w.bridge.lamps.ask(do="adjust", id=id, spacing=50)
    w.click("Desk", seconds=.8)
    table.select([id], "only")
    before = []
    for length in ("300", "600"):
        table.setNumber("length", length)
        w.spin(15, lambda: many() == 2 * int(length) // 10)
        before.append(many())
    w.click("Effects", seconds=.8)
    w.click(f"Undo: {w.bridge.undoText}")
    w.spin(15, lambda: many() == 60)
    w.spin(.5)
    w.shot("shorter")
    with contextlib.suppress(KeyError):
        page = w.bridge.page
        errors.append(page) if (page["lights"], page["whole"]) != (60, True) else None
    check("page", before == [60, 120] and many() == 60 and w.bridge.device == id and not errors, f"{before} lights, then {many()}, {errors[:1]}")
    w.quiet()


def empty():
    lights, errors = wc.Bytes(), []
    for folder in lights.folders.values():
        folder.rename(smoke.TMP / folder.name)  # unplugged
    wc.display()
    choose("Ice Blue")
    sys.path.insert(0, str(smoke.APP))
    from v4.devices import detect
    detect.search = lambda: []
    sys.excepthook = lambda kind, error, trace: (errors.append(repr(error)), __import__("traceback").print_exception(kind, error, trace))
    w = wc.Window()
    w.spin(8, lambda: w.bridge.frame and w.bridge.scene_now)
    w.spin(2)
    table, room = part(w, "K"), part(w, "R")
    gear, first = w.bridge.devicesFound, {}
    for size in ((1440, 900), (1100, 700)):
        w.view.resize(*size)
        for page in ("Gear", "Desk", "Room"):
            w.click(page, seconds=1.2)
            w.shot(f"empty-{page.lower()}-{size[0]}")
            cut = [i.property("text") for i in wc.texts(w.view.contentItem()) if i.property("truncated")]
            inside = [text for text, _, rect, _ in w.controls() if text in ("Search again", "Add lights") and rect.y() > 130 and rect.bottom() < size[1]]
            first[page, size[0]] = sorted(inside) == ["Add lights", "Search again"] and not cut or (inside, cut)
    check("first", all(one is True for one in first.values()), f"{first}")
    w.view.resize(1440, 900)
    w.click("Room", seconds=1.2)
    in_room = [device.name for device in room.devices]
    room.wishFor("back", "#ff0000")
    w.click("Desk", seconds=.8)
    w.shot("empty")
    on_desk = [thing["name"] for thing in table.property("things")]
    check("desk", not gear and not on_desk and not in_room, f"Gear: {w.bridge.status['text']!r}, Desk {on_desk}, Room {in_room}")
    table.setNumber("width", "170")
    w.spin(.3)
    kept = [device["id"] for one in saved()["desk"]["arrangements"].values() for device in one["devices"]]
    check("saved", not kept, f"{kept}")
    for name in ("Add a region", "Simulate", "Preview", "Layout", "Add waves", "Copy", "All profiles, and ready-made ones", "Change its effects", "Gear", "Calibration", "Copy all as text", "Gear", "Settings", "Next profile", "Gear"):
        if any(text == name for text, *_ in w.controls()):
            w.click(name, seconds=.8)
    w.click("Calibration", seconds=.8)
    items = [w.view.contentItem()]
    texts = [text for i in items if items.extend(i.childItems()) or i.isVisible() and isinstance(text := i.property("text"), str) and text]
    advice = [text for text in texts if "Turn the lights on" in text]
    check("advice", "Calibration" in texts and not w.bridge.off and not advice, f"lights off {w.bridge.off}, {advice}")
    w.bridge.togglePower()
    w.spin(1)
    w.bridge.togglePower()
    w.spin(.5)
    check("pages", not errors, f"{errors}")
    w.quiet()


def offer():
    w, _ = start()
    from v4.system import setup
    rule, real, now = "there is a newer version of the rule that gives access to the lights", w.bridge.live.read, {}
    link = "moving patterns could run smoother on your Bluetooth lights"
    w.bridge.live.read = lambda *_: (frame := real()) and {**frame, **now, "ready": True}
    for job, what in {"renew": rule, "link": link, "renew-link": f"{rule} and {link}"}.items():
        said = f"Your lights work, and {what}"
        now.update(fix=job, status=said)
        w.spin(1)
        button, about = setup.about(job)
        first = [text for text, *_ in w.controls()]
        w.shot(f"offer-{job}")
        w.click("What changes")
        shown = [item.property("text") for item in wc.texts(w.view.contentItem()) if said in (item.property("text") or "")]
        w.shot(f"offer-{job}-brief")
        check(f"{job} short", "What changes" in first and button not in first and w.bridge.working is None and shown == [f"{said}. {setup.BRIEF[job]}"] and len(setup.BRIEF[job]) < 90,
              f"its button is only there after what it does, in one sentence: {shown}")
        w.click("Details")
        for size in ((1440, 900), (1100, 700)):
            w.view.resize(*size)
            w.spin(.8)
            w.shot(f"offer-{job}-{size[0]}")
            shown = [item for item in wc.texts(w.view.contentItem()) if said in (item.property("text") or "")]
            whole = len(shown) == 1 and about in shown[0].property("text") and not shown[0].property("truncated") and shown[0].height() <= shown[0].parentItem().height()
            status, cards = w.bridge.status, w.bridge.devicesFound
            words = [text for text, *_ in w.controls()]
            check(f"{job} at {size[0]}", status["text"] == "2 devices lit" and status["good"] and whole and words.count(button) == 1 and all(d["lit"] and not d["fix"] for d in cards),
                  f"{status['text']!r}, good {status['good']}, whole {whole}, {words.count(button)} button, cards {[(d['name'], d['lit'], d['fix']) for d in cards]}")
        now.update(fix=None, status="")
        w.spin(1)
    w.quiet()


def main(names):
    begun, failed = time.monotonic(), []
    with smoke.sections(__file__, names or SECTIONS, 1) as running:
        for name, process in running:
            said = process.communicate(timeout=300)[0]
            print(f"{name}\n{said}" + (f"ended with {process.returncode}" if process.returncode else ""), flush=True)
            if process.returncode:
                failed.append(name)
    print(f"{time.monotonic() - begun:.0f} s:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    return bool(failed)


if __name__ == "__main__":
    if not os.environ.get("V4_PRIVATE_BUS"):  # never on the user's own bus
        sys.exit(main(sys.argv[1:]))
    signal.signal(signal.SIGALRM, lambda *_: sys.exit("FAIL  no result within 240 s"))
    signal.alarm(240)
    faulthandler.dump_traceback_later(250, exit=True)
    setattr(smoke, sys.argv[1], globals()[sys.argv[1]])
    try:
        smoke.section(sys.argv[1])
    except SystemExit as end:
        print(end.code if isinstance(end.code, str) else "", end="", flush=True)
        os._exit(1 if end.code else 0)
