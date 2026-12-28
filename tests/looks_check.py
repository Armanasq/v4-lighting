#!/usr/bin/env python3
"""Checks looks: layers, conversion of old settings, undo, and what each device shows.

    python3 tests/looks_check.py            all parts
    python3 tests/looks_check.py undo crash some parts

Pass criteria, written before the code. Expected values are written out here by hand, or come from the
old version itself, never from the code under test.
convert   an old file with changed settings, 3 profiles, app rules, an undo step and a key this version does
          not know: every color, number, name, favorite, order, rule and the selected style is found again.
          A device at 50 % that flows keeps Aurora's solid color for the mousepad; mirror and own switch it off
same      for each old style and mousepad mode, the engine draws the converted look the way the old
          renderer drew the old settings (tolerance per style is agreed with the engine first)
old file  profiles.json has the same bytes and time after converting, and a second start converts nothing
bad       10 looks, 9 broken in 9 ways: those are named and dropped, the good one survives; one broken layer
          drops that layer and names it, not the look; the damaged file is kept beside it
future    unknown fields, patterns, devices and groups survive load, edit and save
edit      a change goes into the open look at once; duplicate makes an equal, independent look. The engine
          gets the layers that are on, and idle ones only once the user has been away as long as they say
undo      200 random edits, all undone: the first data again; all redone: the last. Checked against copies
restart   the same with the process ended between every step
drag      100 changes with one token are one step; a new edit after undo drops the redo steps
limit     the 201st step drops the oldest, and the history file stays under its size limit
together  two processes make 200 edits each at the same time: all 400 are there and both files are valid
crash     killed 50 times while saving: the file always loads, and holds the data before or after the edit
show      every combination of desk and device, rule and choice, look, released and deleted look, against a
          table written by hand
rules     a rule and a choice by hand follow a renamed look; a deleted one is reported and does no harm
cycle     next and previous go through the favorites, or all, around the end; devices with their own look keep it
files     an exported look comes back the same on a computer without the groups; old profile files can be read
layers    a file with a look of 16 layers and one of 20: the first comes in whole, the second with its lowest 16, which are those that the
          engine draws, and its name and the 4 are told. In looks.json too, whose copy keeps all 20
disk      no space for the first or the second file: the edit is refused and stays refused, what was there and its undo steps
          are still there, and nothing is left lying around. A new start without space shows the looks unsaved
kept      a damaged file is still there after another one was damaged; one that may not be read is never replaced; one that
          can't be copied stops nothing
hostile   numbers no float can hold, 500 lists in each other, half characters and NaN in fields this version does not know:
          the file loads, and the next edit can be saved. 3000 old and 3000 new files with 1 to 3 random faults: the same, and
          a second look at the result finds no fault. Every place in the desk and the room can be worked out from it
grip      a drag that moves a device now this way, now that way is as large as its beginning and its end say, and an
          equal token after a new start or for something else begins a new step
too many  the 101st region is refused in words, not dropped in silence
moved     the arrangement that the desk in the room has can be renamed and deleted, and the room follows
message   what the window leaves for the service while that reads the one before is not lost
speed     loading 200 looks with 8 layers each takes under 50 ms, and one edit during a drag under 5 ms
"""
import copy
import json
import logging
import math
import os
import random
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests/support")]
TEMP = tempfile.TemporaryDirectory(prefix="v4-looks-")
os.environ["XDG_RUNTIME_DIR"] = TEMP.name  # locks of its own, not those of the running app

from v4.core import changes, convert as convert_module, looks, settings  # noqa: E402
from v4.core.store import Store, read_looks  # noqa: E402

PAD, KEYS = "1532:0c02", "1532:0287"


def folder(name, files=()):
    path = Path(TEMP.name) / name
    path.mkdir()
    for file, content in dict(files).items():
        (path / file).write_text(content if isinstance(content, str) else json.dumps(content))
    return path


def text(store):
    return store.path.read_text(), store.history.read_text()


def core(data):
    """The data without what every save changes."""
    data = copy.deepcopy(data)
    del data["revision"], data["showing"]["at"]
    return data


def refused(function, *arguments):
    try:
        function(*arguments)
    except ValueError as error:
        return str(error)
    raise AssertionError("this should have been refused")


def simple(*names, **more):
    return {"version": 1, "revision": 1, "looks": [
        {"name": n, "layers": [{"id": 1, "pattern": "sync", "colors": [i]}]} for i, n in enumerate(names)], **more}


OLD = {
    "sync": {"seconds": 12.5, "colors": [0x010203, 0x040506]},
    "aurora": {"seconds": 3.25, "colors": [0x111111, 0x222222, 0x333333], "per_key": False, "fade": True, "hold": True,
               "independent": True, "random_next": True, "randomness": 35, "constant": False, "constant_seed": 0,
               "pad": {"mode": "solid", "seconds": 8.5, "colors": [0x444444, 0x555555], "solid": 0x666666, "key": [5, 1],
                       "shuffle": True}},
    "ember": {"seconds": 4.75, "colors": [0x777777]},
    "ice": {"seconds": 6.0, "colors": [0xD0D0D0]},  # as applying Zed left it
    "drop": {"seconds": 2.25, "colors": [0x999999, 0xAAAAAA], "echo": False, "water": False},
    "wave": {"seconds": 6.25, "colors": [0x565656], "direction": 90, "size": 450},
    "music": {"seconds": 1.0, "colors": [0xBBBBBB, 0xCCCCCC], "gain": -7, "release": .33},
    "app": {"brightness": 64, "idle_minutes": 12, "later": "kept"},
    "profiles": [
        {"name": "Zed", "style": "ice", "favorite": False, "settings": {"seconds": 6.0, "colors": [0xD0D0D0]}, "note": "mine"},
        {"name": "Ice Blue", "style": "music", "favorite": True,
         "settings": {"seconds": 1.0, "colors": [0xE0E0E0], "gain": 5, "release": .5}},
        {"name": "abc", "style": "sync", "favorite": True, "settings": {"seconds": 7.5, "colors": [0xF0F0F0, 0x0F0F0F]}}],
    "profile": "Zed", "apps": {"firefox": "Zed", "doom.exe": "drop", "gone": "Deleted One"},
    "undo": {"selected": "music", "profile": "", "style": "ice", "settings": {"seconds": 6.0, "colors": [0x123456]}},
    "something_new": {"a": [1, 2]},
}


def convert():
    old = copy.deepcopy(OLD)
    store = Store(folder("convert", {"profiles.json": old, "style.txt": "ice"}))
    data = store.data
    assert store.problems == [], store.problems
    assert [look["name"] for look in data["looks"]] == [
        "Synced Rainbow", "Per-Key Aurora", "Ember", "Ice Blue 2", "Traveling Wave", "Water Drop", "Music Spectrum", "Zed",
        "Ice Blue", "abc"]
    assert [look["favorite"] for look in data["looks"]] == [False] * 8 + [True, True]
    layers = {look["name"]: look["layers"] for look in data["looks"]}
    assert layers["Synced Rainbow"] == [{"id": 1, "pattern": "sync", "colors": [0x010203, 0x040506], "seconds": 12.5}]
    assert layers["Ember"] == [{"id": 1, "pattern": "sync", "colors": [0x777777], "seconds": 4.75}]
    assert layers["Water Drop"] == [
        {"id": 1, "pattern": "drop", "colors": [0x999999, 0xAAAAAA], "seconds": 2.25, "echo": 0}]
    assert layers["Music Spectrum"] == [{"id": 1, "pattern": "music", "colors": [0xBBBBBB, 0xCCCCCC], "seconds": 1.0,
                                         "gain": -7, "release": .33, "attack": 0, "floor": 0, "auto_gain": 0}]
    assert (layers["Ice Blue"][0]["gain"], layers["Ice Blue"][0]["release"], layers["Ice Blue"][0]["colors"]) == (5, .5, [0xE0E0E0])
    assert layers["abc"] == [{"id": 1, "pattern": "sync", "colors": [0xF0F0F0, 0x0F0F0F], "seconds": 7.5}]
    assert layers["Traveling Wave"] == [
        {"id": 1, "pattern": "wave", "colors": [0x565656], "seconds": 6.25, "direction": 90, "scale": 450}]
    keys, solid, key, cycle = layers["Per-Key Aurora"]
    assert keys == {"id": 1, "pattern": "steps", "colors": [0x111111, 0x222222, 0x333333], "seconds": 3.25,
                    "randomness": .35, "per_key": 0, "softness": 1 / 3}
    assert solid["colors"] == [0x666666] and solid.get("on", True) and solid["lights"] == [{"device": PAD}]
    assert key["pattern"] == "follow" and key["from"] == {"device": KEYS, "keys": ["LCtrl"]} and key["on"] is False
    assert (cycle["colors"], cycle["seconds"], cycle["pattern"], cycle["on"]) == ([0x444444, 0x555555], 4.25, "drift", False)
    assert data["showing"]["look"] == "Zed" and data["showing"]["off"] is False
    assert data["rules"] == {"firefox": {"look": "Zed"}, "doom.exe": {"look": "Water Drop"}, "gone": {"look": "Deleted One"}}
    assert data["app"] == {"brightness": 64, "idle_minutes": 12, "shortcuts": True, "tray": True, "later": "kept"}
    assert data["something_new"] == {"a": [1, 2]} and data["looks"][7]["note"] == "mine"
    assert not {"profiles", "profile", "apps", "undo", "sync"} & data.keys()
    assert store.undo() and looks.find(store.data, "Ice Blue 2")["layers"][0]["colors"] == [0x123456]
    assert store.data["showing"]["look"] == "Music Spectrum"
    # what each selection becomes
    for number, (style, profile, name, off) in enumerate([
            ("off", "", "Synced Rainbow", True), ("drop", "Zed", "Water Drop", False), ("ice", "", "Ice Blue 2", False)]):
        made = Store(folder(f"selected{number}", {"profiles.json": {**old, "profile": profile}, "style.txt": style})).data
        assert (made["showing"]["look"], made["showing"]["off"]) == (name, off), (style, made["showing"])
    # the four ways of the mousepad, and what a device entry does to them
    aurora = {**OLD["aurora"], "hold": False}
    modes = {"shared": [0x111111, 0x222222, 0x333333], "key": None, "cycle": [0x444444, 0x555555], "solid": [0x666666]}
    for number, (mode, colors) in enumerate(modes.items()):
        for random_next in (False, True):
            old["aurora"] = {**aurora, "random_next": random_next, "pad": {**aurora["pad"], "mode": mode}}
            made = Store(folder(f"pad{number}{random_next}", {"profiles.json": old})).data
            used = [x for x in looks.find(made, "Per-Key Aurora")["layers"][1:] if x.get("on", True)]
            follows = "LCtrl" if mode == "key" else "H" if mode == "shared" and random_next else None
            assert len(used) == 1 and (used[0]["from"]["keys"] == [follows] if follows else used[0]["colors"] == colors), used
    for mode, on in (("flow", True), ("mirror", False), ("own", False)):
        devices = {PAD: {"mode": mode, "style": "drop", "brightness": 50}}
        made = Store(folder("device-" + mode, {"profiles.json": {**OLD, "devices": devices}})).data
        solid = looks.find(made, "Per-Key Aurora")["layers"][1]
        assert solid["colors"] == [0x666666] and solid.get("on", True) is on
        assert made["devices"] == {PAD: {"mode": mode, "look": "Water Drop", "brightness": 50}}
        looks.show(made, "Per-Key Aurora")
        found, how, level = looks.shown(made, [PAD, KEYS], main=KEYS)[PAD]
        assert (found["name"], how, level) == ("Water Drop" if mode == "own" else "Per-Key Aurora", mode, .64 * .5)
    # nothing there, and a file that can't be read
    assert len(Store(folder("empty")).data["looks"]) == len(settings.STYLES)
    broken = Store(folder("unreadable", {"profiles.json": "{"}))
    assert broken.problems and broken.data["looks"]
    return "10 looks, 8 mousepad cases, 3 device modes"


def same():
    """Each converted look against what the present app gives the engine for the same settings. The sound settings
    are the engine's now; before, the listener had them."""
    import first_renderer
    rng, count = random.Random(3), 0
    for _ in range(300):
        old = copy.deepcopy(settings.DEFAULTS)
        for style in settings.STYLES:
            values = old[style]
            values.update(seconds=round(rng.uniform(.1, 60), 2), colors=[rng.randrange(1 << 24) for _ in range(rng.randrange(1, 9))])
            for key, value in values.items():
                if type(value) is bool:
                    values[key] = rng.random() < .5
        old["aurora"].update(randomness=rng.randrange(101), constant_seed=rng.randrange(1 << 40))
        old["wave"].update(direction=rng.randrange(361), size=rng.randrange(100, 2000))
        old["drop"].update(thickness=rng.randrange(60, 400), fade_time=rng.uniform(.2, 20), edges=rng.randrange(3))
        old["music"].update(gain=rng.randrange(-18, 31), release=rng.uniform(.01, 2))
        old, problems = settings.clean(old)
        assert not problems
        for style, look in zip(settings.STYLES, convert_module.convert(old)[0]["looks"]):
            layer = {key: value for key, value in look["layers"][0].items() if key != "id"}
            expected = first_renderer.look(style, old)
            if style == "music":
                expected.update(gain=old["music"]["gain"], release=old["music"]["release"])
            assert look["original"] == style and layer == expected, (style, layer, expected)
            count += 1
    return f"{count} looks ask the engine for the same. Drawn pictures are NOT compared: the engine has no layers yet"


def old_file():
    path = folder("old", {"profiles.json": OLD, "style.txt": "ice"})
    file = path / "profiles.json"
    os.utime(file, (1e9, 1e9))
    before = file.read_bytes(), file.stat().st_mtime_ns
    store = Store(path)
    with store.edit("Rename") as data:
        looks.rename(data, "Zed", "Zoe")
    written = text(store)
    assert looks.find(Store(path).data, "Zoe") and text(store) == written, "a second start changed something"
    assert (file.read_bytes(), file.stat().st_mtime_ns) == before
    return "same bytes and time"


def bad():
    layers = [{"pattern": "sync"}]
    broken = [7, {"layers": layers}, {"name": 5, "layers": layers}, {"name": " ", "layers": layers},
              {"name": "x" * 41, "layers": layers}, {"name": "GOOD", "layers": layers}, {"name": "Next", "layers": layers},
              {"name": "No layers"}, {"name": "Odd layers", "layers": {"a": 1}}]
    content = json.dumps({"looks": [{"name": "Good", "layers": layers}, *broken]})
    store = Store(folder("bad", {"looks.json": content}))
    assert [look["name"] for look in store.data["looks"]] == ["Good"]
    assert store.problems == ["look number 2", "look number 3", "look number 4", "look ' '", f"look {'x' * 40!r}",
                              "look 'GOOD'", "look 'Next'", "look 'No layers'", "look 'Odd layers'"], store.problems
    assert store.path.with_name("looks.broken.json").read_text() == content
    good = {"id": 5, "pattern": "sync"}
    faults = [3, {}, {"pattern": 1}, {"pattern": "a", "colors": []}, {"pattern": "a", "colors": [1, -1]},
              {"pattern": "a", "colors": [True]}, {"pattern": "a", "opacity": "1"}, {"pattern": "a", "on": 1},
              {"pattern": "a", "keys": {"A": "red"}}, {"pattern": "a", "lights": {}}, {"pattern": "a", "lights": ["A"]},
              {"pattern": "a", "lights": [{"cells": [[1]]}]}, {"pattern": "a", "from": "H"}, {"pattern": "a", "seconds": None},
              '{"pattern": "a", "scale": NaN}', '{"pattern": "a", "opacity": Infinity}', '{"pattern": "a", "x": [1e999]}']
    for number, fault in enumerate(faults):
        content = json.dumps({"looks": [{"name": "One", "layers": [good, "FAULT", good]}]})
        content = content.replace('"FAULT"', fault if isinstance(fault, str) else json.dumps(fault))
        store = Store(folder(f"layer{number}", {"looks.json": content}))
        found = store.data["looks"][0]["layers"]
        assert found == [good, {**good, "id": 6}], (fault, found)
        assert len(store.problems) == 1 and store.problems[0].startswith("look 'One', layer 2"), (fault, store.problems)
    # anything else that is wrong is named, and the rest stays
    raw = simple("A", "B", groups={"numpad": [], "G": [{"device": "d", "keys": ["Q"]}], "H": 3}, showing={"look": "nobody"},
                 devices={"p": {"mode": "fly"}, "q": {"brightness": 40}}, rules={"a": "B", "b": {"look": "B"}, "c": {}},
                 app={"brightness": 400})
    raw["looks"][1].update(tempo=99, favorite="yes", category=4)
    data, problems = looks.clean(raw)
    assert sorted(problems) == sorted([
        "groups 'numpad'", "groups 'H'", "devices 'p'", "rules 'a'", "rules 'c'", "app.brightness", "showing.look",
        "look 'B': tempo", "look 'B': favorite", "look 'B': category"]), problems
    assert data["groups"].keys() == {"G"} and data["devices"] == {"q": {"mode": "flow", "look": "", "brightness": 40}}
    assert data["looks"][1]["tempo"] == 1 and data["showing"]["look"] == "A"
    # a damaged file while the app runs: the last good looks stay, and the file is kept
    store = Store(folder("cut", {"looks.json": simple("A", "B")}))
    store.path.write_text('{"looks": [{"na')
    assert store.refresh() and store.problems and len(store.data["looks"]) == 2
    store.show("B")
    assert store.path.with_name("looks.broken.json").read_text() == '{"looks": [{"na'
    assert Store(store.path.parent).data == store.data

    def save(wrong):
        with store.edit("Wrong") as data:
            data["looks"][0] = wrong
    before = text(store)
    for wrong in ({"name": "A", "layers": [{"pattern": 3}]}, {"name": "A", "layers": [{"pattern": "a", "scale": float("nan")}]}):
        refused(save, wrong)
        assert text(store) == before
    return f"9 looks, {len(faults)} layers, 10 other values"


def future():
    raw = simple("A", "B", new_part={"x": [1, {"y": None}]}, groups={"G": [{"device": "9999:0001", "keys": ["Ü"], "z": 1}]},
                 devices={"net:lamp": {"mode": "flow", "look": "", "brightness": 10, "curve": [1, 2]}},
                 showing={"look": "A", "off": False, "at": 1.0, "why": "x"},
                 rules={"app": {"look": "A", "hours": [8, 17]}})
    raw["looks"][0].update(theme="dark", layers=[{"id": 4, "pattern": "hologram", "blend": "twist", "depth": {"a": 1},
                                                  "lights": [{"device": "9999:0001", "ring": 3}, {"group": "Lost"}]}])
    store = Store(folder("future", {"looks.json": raw}))
    assert not store.problems, store.problems
    with store.edit("Tempo") as data:
        data["looks"][1]["tempo"] = 2.
    saved = json.loads(store.path.read_text(encoding="utf-8"))

    def inside(small, large, where=""):
        for key, value in small.items():
            assert key in large, where + key
            if isinstance(value, dict):
                inside(value, large[key], where + key + ".")
            elif key not in ("looks", "revision"):
                assert large[key] == value, where + key
    inside(raw, saved)
    for number in range(2):
        inside(raw["looks"][number], saved["looks"][number])
    return "kept"


def edit():
    store = Store(folder("edit", {"looks.json": simple("A", "B")}))
    other = Store(store.path.parent)
    with store.edit("Color") as data:
        looks.find(data, "a")["layers"][0]["colors"] = [0xABCDEF]
    assert json.loads(store.path.read_text())["looks"][0]["layers"][0]["colors"] == [0xABCDEF]
    assert other.refresh() and other.data == store.data and not other.refresh()
    with store.edit("Duplicate") as data:
        assert looks.duplicate(data, "A") == "A 2"
    first, second = store.data["looks"][:2]
    assert second["name"] == "A 2" and second["layers"] == first["layers"]
    # a copy of a copy counts on; a number that counts no copies stays
    assert looks.free_name(["Fire", "Fire 2"], "Fire 2") == "Fire 3" and looks.free_name(["Fire", "fire 3"], "FIRE 3") == "FIRE 2"
    assert looks.free_name(["Zone 51"], "Zone 51") == "Zone 51 2" and looks.free_name(["Zone 51", "Zone 51 2"], "Zone 51 2") == "Zone 51 3"
    with store.edit("Color") as data:
        looks.find(data, "A 2")["layers"][0]["colors"] = [1]
    assert store.data["looks"][0]["layers"][0]["colors"] == [0xABCDEF]
    with store.edit("Layers") as data:
        look = looks.find(data, "B")
        assert [looks.add_layer(look, {"pattern": "p"}) for _ in range(15)] == list(range(2, 17))
        refused(looks.add_layer, look, {"pattern": "p"})
        look["layers"].insert(0, look["layers"].pop())
        look["layers"].remove(looks.layer(look, 3))
        assert looks.add_layer(look, {"pattern": "p", "id": 1}, 0) == 17
    assert [entry["id"] for entry in store.data["looks"][2]["layers"]] == [17, 16, 1, 2, *range(4, 16)]
    with store.edit("Same colors") as data:
        one, two = data["looks"][2]["layers"][:2]
        one["colors"] = two["colors"] = [1, 2]
    with store.edit("Color") as data:
        data["looks"][2]["layers"][0]["colors"][0] = 9
    assert [entry["colors"] for entry in store.data["looks"][2]["layers"][:2]] == [[9, 2], [1, 2]]
    before = text(store)
    with store.edit("Nothing"):
        pass

    def save(change):
        with store.edit("Wrong") as data:
            change(data)
    for change in (lambda d: looks.rename(d, "A", "b"), lambda d: looks.rename(d, "A", "off"), lambda d: looks.delete(d, "?"),
                   lambda d: [looks.delete(d, name) for name in ("A", "B", "A 2")]):
        refused(save, change)
    assert text(store) == before
    # what the engine gets
    data = simple("A", groups={"Mine": [{"device": "d1", "keys": ["W"]}, {"keys": ["S"]}]})
    data["looks"][0].update(tempo=2., layers=[
        {"id": 1, "pattern": "p", "label": "x", "on": False},
        {"id": 2, "pattern": "p", "label": "x", "on": True, "lights": [{"group": "Mine"}, {"group": "numpad"}]},
        {"id": 3, "pattern": "p", "lights": [{"group": "Mine", "device": "d2"}]},
        {"id": 4, "pattern": "p", "lights": [{"group": "Lost"}]}, {"id": 5, "pattern": "p"}])
    data, problems = looks.clean(data)
    assert not problems and looks.drawable(data, data["looks"][0]) == {"tempo": 2, "layers": [
        {"id": 2, "pattern": "p", "lights": [{"device": "d1", "keys": ["W"]}, {"keys": ["S"]}, {"group": "numpad"}]},
        {"id": 3, "pattern": "p", "lights": [{"device": "d2", "keys": ["S"]}]},
        {"id": 4, "pattern": "p", "lights": []}, {"id": 5, "pattern": "p"}]}
    # effects for some keys in the three roles: always, when you type, when idle
    data["looks"][0]["layers"] = [
        {"id": 1, "pattern": "base"}, {"id": 2, "pattern": "ripple", "when": "typing", "lights": [{"device": KEYS, "keys": ["W"]}]},
        {"id": 3, "pattern": "stars", "when": "idle"}, {"id": 4, "pattern": "rain", "when": "idle", "after": 300},
        {"id": 5, "pattern": "fire", "when": "idle", "after": 5, "on": False}]
    data, problems = looks.clean(data)
    look = data["looks"][0]
    assert not problems and looks.wakes(look) == [60, 300]
    for idle, expected in ((0, [1, 2]), (59.9, [1, 2]), (60, [1, 2, 3]), (300, [1, 2, 3, 4])):
        assert [entry["id"] for entry in looks.drawable(data, look, idle)["layers"]] == expected, idle
    assert looks.drawable(data, look, 99)["layers"][2] == {"id": 3, "pattern": "stars"}
    return "ok"


def random_edit(data, rng):
    """One change of any kind the window can make."""
    look = rng.choice(data["looks"])
    layer = rng.choice(look["layers"]) if look["layers"] else {}
    names = [entry["name"] for entry in data["looks"]]

    def move(items):
        items.insert(rng.randrange(len(items)), items.pop(rng.randrange(len(items))))
    rng.choice([
        lambda: looks.add(data, rng.choice(["Fire", "Ice", "Sky"]), [{"pattern": "wave", "colors": [rng.randrange(1 << 24)]}]),
        lambda: looks.duplicate(data, look["name"]),
        lambda: looks.rename(data, look["name"], looks.free_name(names, f"N{rng.randrange(99)}")),
        lambda: looks.delete(data, look["name"]) if len(names) > 1 else None,
        lambda: move(data["looks"]),
        lambda: rng.shuffle(data["looks"]),
        lambda: look["layers"] and move(look["layers"]),
        lambda: len(look["layers"]) < 16 and looks.add_layer(look, {"pattern": "rain"}, rng.randrange(len(look["layers"]) + 1)),
        lambda: look["layers"] and look["layers"].remove(layer),
        lambda: layer.update(opacity=rng.random()),
        lambda: layer.pop("opacity", None),
        lambda: layer.setdefault("lights", []).append({"group": rng.choice(["main", "G1", "G2"])}),
        lambda: layer.update(keys={"W A": rng.randrange(1 << 24)}),
        lambda: look.update(tempo=rng.uniform(.25, 4), favorite=rng.random() < .5),
        lambda: data["groups"].update({f"G{rng.randrange(3)}": [{"device": KEYS, "keys": rng.sample("QWERTY", 3)}]}),
        lambda: data["groups"].pop("G1", None),
        lambda: data["rules"].update({f"app{rng.randrange(4)}": {"look": look["name"]}}),
        lambda: data["rules"].pop("app1", None),
        lambda: looks.show(data, look["name"]),
        lambda: looks.set_device(data, PAD, mode=rng.choice(looks.MODES), look=look["name"], brightness=rng.randrange(101)),
        lambda: data["app"].update(brightness=rng.randrange(101)),
        lambda: data["desk"].update(snap=rng.random() < .5)])()


def undo(fresh=False, seeds=5, steps=200):
    """`fresh` reads everything from disk again before each step."""
    for seed in range(seeds):
        rng = random.Random(seed)
        store = Store(folder(f"undo{seed}{fresh}", {"looks.json": simple("A", "B", "C")}))
        kept = [core(store.data)]
        while len(kept) <= steps:
            with store.edit(f"Edit {len(kept)}") as data:
                random_edit(data, rng)
            if core(store.data) != kept[-1]:
                kept.append(core(store.data))
        for way, order in ((Store.undo, range(steps - 1, -1, -1)), (Store.redo, range(1, steps + 1))):
            for number in order:
                store = Store(store.path.parent) if fresh else store
                assert way(store) == f"Edit {number + (order.step < 0)}", (seed, number)
                assert core(store.data) == kept[number], f"seed {seed}, step {number}"
                assert core(looks.clean(json.loads(store.path.read_text()))[0]) == kept[number]
            assert way(store) is None
        assert store.waiting() == (f"Edit {steps}", None)
    return f"{steps} steps, {seeds} times"


def restart():
    return undo(fresh=True, seeds=2)


def drag():
    store = Store(folder("drag", {"looks.json": simple("A", "B")}))
    first = core(store.data)
    for number in range(100):
        with store.edit("Tempo of A", drag="one") as data:
            data["looks"][0]["tempo"] = 1 + number / 100
            data["looks"][0]["layers"][0]["opacity"] = number / 100
    assert len(store.steps["done"]) == 1 and store.undo() == "Tempo of A" and core(store.data) == first
    assert store.undo() is None and store.redo() and store.data["looks"][0]["tempo"] == 1.99
    with store.edit("Tempo of A", drag="two") as data:
        data["looks"][0]["tempo"] = 3
    assert len(store.steps["done"]) == 2
    with store.edit("Tempo of A", drag="two") as data:
        data["looks"][0]["tempo"] = 1.99
    assert len(store.steps["done"]) == 1, "a slider that is back where it was left a step"
    store.undo()
    with store.edit("Other", drag="one") as data:
        data["looks"][1]["tempo"] = 2
    assert store.waiting() == ("Other", None) and store.redo() is None
    store.show("B")
    at, steps = store.data["showing"]["at"], store.steps["done"][:]
    time.sleep(.01)
    store.show("B")
    assert store.data["showing"]["at"] > at and store.steps["done"] == steps, "choosing again counts, but is no step"
    return "ok"


def limit():
    store = Store(folder("limit", {"looks.json": simple("A", "B")}))
    for number in range(1, 206):
        with store.edit(f"Edit {number}") as data:
            data["app"]["idle_minutes"] = number
    assert len(store.steps["done"]) == 200 and json.loads(store.steps["done"][0])["text"] == "Edit 6"
    while store.undo():
        pass
    assert store.data["app"]["idle_minutes"] == 5
    for number in range(40):
        with store.edit("Large") as data:
            data["looks"][0]["layers"][0]["colors"] = [number] * 10000
    size = store.history.stat().st_size
    assert size < 1_200_000 and len(store.steps["done"]) > 5
    return f"200 steps, {size / 1e6:.2f} MB"


def child(code, *arguments):
    return subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT)!r})\n" + code, *map(str, arguments)],
                            stdout=subprocess.PIPE, text=True)


def together():
    path = folder("together", {"looks.json": simple("A", "B")})
    code = """
from pathlib import Path
from v4.core.store import Store
import random, time
store, me = Store(Path(sys.argv[1])), sys.argv[2]
store.path.with_name(me).touch()
while not all(store.path.with_name(name).exists() for name in "XY"):  # start together
    time.sleep(.0001)
for i in range(200):
    with store.edit(f"{me} {i}") as data:
        data["groups"][f"{me} {i}"] = []
    time.sleep(random.uniform(0, .002))
"""
    workers = [child(code, path, name) for name in "XY"]
    assert [worker.wait(60) for worker in workers] == [0, 0]
    store = Store(path)
    assert set(store.data["groups"]) == {f"{name} {i}" for name in "XY" for i in range(200)} and not store.problems
    history = json.loads(store.history.read_text())
    assert store.data["revision"] == 401 == history["revision"]
    order = [step["text"][0] for step in history["done"]]
    mixed = sum(a != b for a, b in zip(order, order[1:]))
    assert mixed > 40, "they did not run at the same time"
    for _ in range(200):
        assert store.undo()
    assert len(store.data["groups"]) == 200
    return f"400 edits, changed hands {mixed} times in the last 200"


def crash():
    path = folder("crash", {"looks.json": simple("A", "B")})
    code = """
from pathlib import Path
from v4.core.store import Store
store = Store(Path(sys.argv[1]))
store.waiting()
n = store.data["looks"][0]["layers"][0]["colors"][0]
while True:
    n += 1
    with store.edit(f"Edit {n}") as data:
        for look in data["looks"]:
            look["layers"][0]["colors"] = [n] * 3000
    print(n, flush=True)
"""
    with Store(path).edit("Edit 0") as data:
        for look in data["looks"]:
            look["layers"][0]["colors"] = [0] * 3000
    rng, between, last = random.Random(1), 0, 0
    for _ in range(50):
        worker = child(code, path)
        assert worker.stdout.readline()
        time.sleep(rng.uniform(0, .02))
        worker.kill()
        reported = [int(line) for line in worker.communicate()[0].splitlines() if line]
        raw, history = json.loads((path / "looks.json").read_text()), json.loads((path / "history.json").read_text())
        between += history["revision"] != raw["revision"]
        store = Store(path)
        a, b = (look["layers"][0]["colors"] for look in store.data["looks"])
        assert a == b == [a[0]] * 3000 and not store.problems, "half an edit"
        assert a[0] >= max([last, *reported]), "a finished edit is gone"
        waiting = store.waiting()[0]  # takes the lock, so it completes what was cut off
        last = store.data["looks"][0]["layers"][0]["colors"][0]
        assert last in (a[0], a[0] + 1) and waiting == f"Edit {last}"
        assert store.undo() == f"Edit {last}" and store.data["looks"][0]["layers"][0]["colors"][0] == last - 1
        assert store.redo() == f"Edit {last}"
    # cut off exactly between the two files, which the kills above may miss
    for action in ("show", "undo", "redo"):
        before = store.path.read_bytes()
        store.show("B" if store.data["showing"]["look"] == "A" else "A") if action == "show" else getattr(store, action)()
        after, waiting = core(store.data), store.waiting()
        store.path.write_bytes(before)
        store = Store(path)
        assert core(store.data) != after and store.waiting() == waiting and core(store.data) == after, action
    return f"50 kills, {between} of them between the two files, then 3 more there by hand"


def show():
    data, _ = looks.clean(simple(
        "Desk", "Own", "Rule", "RulePad", devices={PAD: {"mode": "own", "look": "Own", "brightness": 50}},
        rules={"all": {"look": "Rule"}, "pad": {"devices": {PAD: "RulePad"}}, "both": {"look": "Rule", "devices": {PAD: "RulePad"}},
               "lost": {"look": "Gone", "devices": {PAD: "Gone"}}},
        showing={"look": "Desk", "off": False}, app={"brightness": 80, "idle_minutes": 0}))
    # mode, lights, app in front: what the keyboard shows, what the mousepad shows, and how
    table = """
        flow   on  -     Desk  Desk    flow      mirror on  -     Desk  Desk    mirror    own    on  -     Desk  Own     own
        flow   on  all   Rule  Rule    flow      mirror on  all   Rule  Rule    mirror    own    on  all   Rule  Own     own
        flow   on  pad   Desk  RulePad own       mirror on  pad   Desk  RulePad own       own    on  pad   Desk  RulePad own
        flow   on  both  Rule  RulePad own       mirror on  both  Rule  RulePad own       own    on  both  Rule  RulePad own
        flow   on  lost  Desk  Desk    flow      mirror on  lost  Desk  Desk    mirror    own    on  lost  Desk  Own     own
        flow   on  other Desk  Desk    flow      mirror on  other Desk  Desk    mirror    own    on  other Desk  Own     own
        flow   off -     -     -       flow      mirror off -     -     -       mirror    own    off -     -     -       own
        flow   off all   Rule  Rule    flow      mirror off all   Rule  Rule    mirror    own    off all   Rule  Own     own
        flow   off pad   -     RulePad own       mirror off pad   -     RulePad own       own    off pad   -     RulePad own
        flow   off both  Rule  RulePad own       mirror off both  Rule  RulePad own       own    off both  Rule  RulePad own
        flow   off lost  -     -       flow      mirror off lost  -     -       mirror    own    off lost  -     -       own
        deleted on -     Desk  Desk    flow      deleted on all   Rule  Rule    flow      deleted off -    -     -       own
    """.split()
    rows = [table[i:i + 6] for i in range(0, len(table), 6)]
    for mode, lights, app, keyboard, pad, how in rows:
        now = copy.deepcopy(data)
        now["devices"][PAD].update({"mode": "own", "look": "Gone"} if mode == "deleted" else {"mode": mode})
        now["showing"]["off"] = lights == "off"
        found = looks.shown(now, [PAD, KEYS], app.upper().replace("-", ""), KEYS)
        names = [found[d][0]["name"] if found[d][0] else "-" for d in (KEYS, PAD)]
        assert (*names, found[PAD][1]) == (keyboard, pad, how), (mode, lights, app, names, found[PAD][1])
        assert found[KEYS][2] == .8 and found[PAD][2] == .4
    data["devices"] = {KEYS: {**looks.SHOWN, "mode": "own", "look": "Own"}, PAD: {**looks.SHOWN, "mode": "mirror"}}
    assert looks.shown(data, [PAD, KEYS], main=KEYS)[PAD][0]["name"] == "Own", "mirrors what the keyboard shows"
    assert looks.shown(data, [PAD], main=KEYS)[PAD][:2] == (looks.find(data, "Desk"), "flow"), "no keyboard to mirror"
    return f"{len(rows)} rows"


def rules():
    raw = simple("A", "B", "C", rules={"x": {"look": "B"}, "y": {"devices": {PAD: "B", "z": "C"}}},
                 devices={PAD: {"mode": "own", "look": "B"}}, showing={"look": "B"})
    store = Store(folder("rules", {"looks.json": raw}))
    first = core(store.data)
    with store.edit("Rename B") as data:
        looks.rename(data, "b", " Bee ")
    data = store.data
    assert (data["rules"]["x"]["look"], data["rules"]["y"]["devices"], data["devices"][PAD]["look"], data["showing"]["look"]) \
        == ("Bee", {PAD: "Bee", "z": "C"}, "Bee", "Bee") and not looks.dangling(data)
    assert store.undo() and core(store.data) == first
    with store.edit("Delete B") as data:
        looks.delete(data, "B")
    data = store.data
    assert sorted(looks.dangling(data)) == [("rule", "x", "B"), ("rule", "y", "B")] and (data["devices"][PAD]["mode"], data["devices"][PAD]["look"]) == ("flow", "")
    assert data["showing"]["look"] == "C" and looks.shown(data, [PAD], "x")[PAD][0]["name"] == "C"
    assert Store(store.path.parent).problems == []
    assert store.undo() and core(store.data) == first
    with store.edit("Follow the desk") as data:
        looks.set_device(data, PAD, mode="flow")
    assert store.data["devices"][PAD] == {"mode": "flow", "look": "B", "brightness": 100} and store.undo()
    return "ok"


def cycle():
    store = Store(folder("cycle", {"looks.json": simple("A", "B", "C", "D", devices={PAD: {"mode": "own", "look": "B"}})}))
    assert [store.choose("next") for _ in range(5)] == list("BCDAB")
    assert looks.shown(store.data, [PAD])[PAD][0]["name"] == "B"
    assert [store.choose("previous-profile") for _ in range(3)] == list("ADC")
    assert looks.shown(store.data, [PAD])[PAD][0]["name"] == "B"
    with store.edit("Favorites") as data:
        for name in "BD":
            looks.find(data, name)["favorite"] = True
    assert [store.choose("next-profile") for _ in range(4)] == list("BDBD")  # C is showing, which is none of them
    assert [look["name"] for look in looks.in_order(store.data)] == list("BDAC")
    assert store.choose("off") == "off" and store.data["showing"]["off"] and store.data["showing"]["look"] == "D"
    assert store.choose("next") == "B" and not store.data["showing"]["off"]
    assert store.undo() == "Show B" and store.data["showing"]["off"]
    store = Store(folder("keys", {"profiles.json": OLD}))
    chosen = [store.choose(what) for what in ("sync", "aurora", "ice", "drop", "music", "ABC", "ember")]
    assert chosen == ["Synced Rainbow", "Per-Key Aurora", "Ice Blue 2", "Water Drop", "Music Spectrum", "abc", "Ember"]
    assert "Ice Blue" in refused(store.choose, "nothing")
    return "ok"


def files():
    raw = simple("A", "B", groups={"Mine": [{"device": KEYS, "keys": ["W"]}]})
    raw["looks"][0]["layers"][0]["lights"] = [{"group": "Mine"}, {"group": "main"}]
    data, _ = looks.clean(raw)
    path = folder("files", {"one.json": looks.exported(data, ["a"]), "old.json": {"profiles": OLD["profiles"]}, "no.json": {}})
    found, problems = read_looks(path / "one.json")
    assert not problems and found[0]["layers"][0]["lights"] == [{"device": KEYS, "keys": ["W"]}, {"group": "main"}]
    assert looks.bring_in(data, found) == ["A 2"] and data["looks"][-1]["layers"] == found[0]["layers"]
    found, problems = read_looks(path / "old.json")
    assert [look["name"] for look in found] == ["Zed", "Ice Blue", "abc"] and not problems
    refused(read_looks, path / "no.json")
    return "ok"


def layers():
    raw = simple("Full", "Over")
    for look, count in zip(raw["looks"], (16, 20)):
        look["layers"] = [{"id": i + 1, "pattern": f"p{i}"} for i in range(count)]
    path = folder("layers", {"looks.json": raw, "file.json": raw})
    found, problems = read_looks(path / "file.json")
    names = [[layer["pattern"] for layer in look["layers"]] for look in found]
    assert names == [[f"p{i}" for i in range(16)]] * 2, [len(one) for one in names]
    assert len(problems) == 1 and "Over" in problems[0] and "4 layers" in problems[0] and "16" in problems[0], problems
    store = Store(path)
    with store.edit("Bring in") as data:
        looks.bring_in(data, found)
    assert [len(look["layers"]) for look in store.data["looks"]] == [16] * 4
    assert len(json.loads((path / "looks.broken.json").read_text())["looks"][1]["layers"]) == 20
    return problems[0]


def message():
    from v4.core import ipc
    read = Path.read_text

    def meanwhile(path, *how, **more):  # the other process leaves the next one just as this one has been read
        text = read(path, *how, **more)
        Path.read_text = read
        ipc.leave("order", "second")
        return text
    ipc.leave("order", "first")
    Path.read_text = meanwhile
    try:
        found = [ipc.collect("order") for _ in range(3)]
    finally:
        Path.read_text = read
    assert found == ["first", "second", None], found
    (ipc.RUNTIME / "order").write_bytes(b"\xff")
    ipc.collect("order")
    left = [path.name for path in ipc.RUNTIME.glob("order*")]
    assert not left, left
    return "each once"


def speed():
    raw = {"looks": [{"name": f"Look {i}", "layers": [
        {"id": n, "pattern": "wave", "colors": [i, n, 255, 65535], "seconds": 5.5, "scale": 400, "direction": 30, "opacity": .5,
         "blend": "add", "lights": [{"device": KEYS, "keys": ["W", "A", "S", "D"]}]} for n in range(1, 9)]} for i in range(200)]}
    store = Store(folder("speed", {"looks.json": raw}))
    def save(number):
        with store.edit("Speed", drag="d") as data:
            data["looks"][70]["layers"][3]["seconds"] = 1 + number / 50

    def cost(function, enough):
        """Median of 20 calls, in the best round of 15 seconds: other programs can only make it slower."""
        def once(number):
            start = time.perf_counter()
            function(number)
            return (time.perf_counter() - start) * 1e3
        best, end = math.inf, time.monotonic() + 15
        while best >= enough and time.monotonic() < end:
            best = min(best, statistics.median(map(once, range(20))))
        return best
    most = 30 if sys.platform == "win32" else 5  # Windows takes far longer to get a file to the disk: 9 to 16 ms were measured
    load, change = cost(lambda _: Store(store.path.parent), 50), cost(save, most)
    result = f"load {load:.1f} ms, edit {change:.1f} ms"
    if (os.cpu_count() or 1) < 8:  # as in native/room_light_check.py: the speed on a build server says nothing about a user's computer
        return f"{result} on {os.cpu_count()} cores, too few to judge the speed"
    assert load < 50 and change < most, result
    return result


def disk():
    import resource
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)  # as with a full disk, writing fails then
    before = resource.getrlimit(resource.RLIMIT_FSIZE)
    for what, colors in (("history.json", 1), ("looks.json", 3000)):  # with many colors it is the larger file
        store = Store(folder(f"disk {what}", {"looks.json": simple("A", "B")}))
        with store.edit("Colors") as data:
            data["looks"][1]["layers"][0]["colors"] = [7] * colors
        with store.edit("First") as data:
            data["looks"][0]["tempo"] = 2.
        good, files = text(store), sorted(store.path.parent.iterdir())
        sizes = [len(file) for file in good]
        resource.setrlimit(resource.RLIMIT_FSIZE, (sizes[0] - 200 if colors > 1 else 10, before[1]))
        try:
            with store.edit("Refused") as data:
                data["looks"][0]["tempo"] = 3.
            raise AssertionError("there was space")
        except OSError:
            pass
        finally:
            resource.setrlimit(resource.RLIMIT_FSIZE, before)
        assert text(store) == good and sorted(store.path.parent.iterdir()) == files, (what, sorted(store.path.parent.iterdir()))
        for again in (store, Store(store.path.parent)):
            assert again.waiting() == ("First", None) and again.data["looks"][0]["tempo"] == 2, (what, again.waiting())
        with store.edit("Later") as data:
            assert data["looks"][0]["tempo"] == 2, "the refused edit came back"
            data["looks"][1]["tempo"] = 1.5
        assert store.undo() == "Later" and store.undo() == "First" and store.data["looks"][0]["tempo"] == 1
    path = folder("disk at the start", {"profiles.json": OLD})
    resource.setrlimit(resource.RLIMIT_FSIZE, (10, before[1]))
    try:
        assert looks.find(Store(path).data, "Zed")
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, before)
    assert [file.name for file in path.iterdir()] == ["profiles.json"], sorted(path.rglob("*"))
    assert looks.find(Store(path).data, "Zed")
    return "both files, and at the first start"


def kept():
    path = folder("kept", {"looks.json": '{"looks": [{"name": "Precious"'})
    Store(path).show("Ember")
    for fault in ("fly", "swim"):
        raw = json.loads((path / "looks.json").read_text())
        raw.update(devices={"x": {"mode": fault}}, revision=raw["revision"] + 1)
        (path / "looks.json").write_text(json.dumps(raw))
        Store(path), Store(path)  # the window and the service
    found = [file.read_text() for file in path.glob("looks.broken*")]
    assert len(found) == 3 and all(sum(word in file for file in found) == 1 for word in ("Precious", "fly", "swim")), found
    if hasattr(os, "geteuid") and os.geteuid():  # to take a file away from its owner: not on Windows, and root keeps it
        path = folder("not mine", {"looks.json": simple("Precious", "B")})
        os.chmod(path / "looks.json", 0)
        store = Store(path)
        assert store.data["looks"] and store.problems
        try:
            store.show("Ember")
            raise AssertionError("a file that nobody read was replaced")
        except PermissionError:
            pass
        os.chmod(path / "looks.json", 0o600)
        assert store.refresh() and store.show("B") == "B" and looks.find(Store(path).data, "Precious")
        path = folder("no copy", {"looks.json": "{"})
        os.chmod(path, 0o500)
        try:
            assert Store(path).problems
        finally:
            os.chmod(path, 0o700)
    return "ok"


def hostile():
    from v4.core import desk, regions, room, scene
    big, deep = "1" + "0" * 400, "[" * 500 + "]" * 500
    layer = '{"looks": [{"name": "A", "layers": [{"pattern": "p", %s}]}, {"name": "B", "layers": []}]}'
    rest = '{"looks": [{"name": "A", "layers": []}, {"name": "B", "layers": []}], %s}'
    files = [layer % f'"{key}": {value}' for key in ("opacity", "scale", "seconds", "after") for value in (big, deep)]
    files += [layer % '"label": "\\ud800"', layer % f'"lights": [{{"device": "d", "x": {deep}}}]', layer % '"from": {"device": "d", "x": NaN}']
    files += [rest % f'"{key}": {value}' for key in ("x", "showing", "app", "change", "groups", "devices", "rules", "regions", "mesh", "desk", "rooms", "revision")
              for value in (big, deep, f'{{"at": {big}}}', f'{{"brightness": {big}, "idle_minutes": NaN}}', '{"new": NaN}', f'{{"new": {deep}}}',
                            '{"R": {"on": "desk", "shape": "box", "new": NaN}}', '{"G": [{"device": "d", "new": NaN}]}')]
    for number, content in enumerate(files):
        store = Store(folder(f"hostile{number}", {"looks.json": content}))
        store.show("B")
        assert store.undo() and store.redo() and Store(store.path.parent).data["showing"]["look"] == "B", content[:200]
    path = folder("hostile old", {"profiles.json": json.dumps(OLD)[:-1] + f', "x": {deep}}}'})
    assert Store(path).problems and refused(read_looks, path / "profiles.json")
    odd = [None, True, False, 0, -1, 1.5, 1e300, float("nan"), float("inf"), 10 ** 400, "", "x" * 300, "\ud800", [], {}, [None], [[1, 2]], {"a": 1}, {"": []}]

    def worse(data):
        """One value anywhere in it becomes another, goes, or comes twice."""
        holder = data
        while True:
            key = rng.choice(list(holder) if isinstance(holder, dict) else range(len(holder)))
            if isinstance(holder[key], (dict, list)) and holder[key] and rng.random() < .8:
                holder = holder[key]
                continue
            if rng.random() < .15:
                del holder[key]
            else:
                holder[key] = copy.deepcopy(rng.choice(odd))
            return
    rng = random.Random(5)
    whole = simple("A", "B", groups={"G": [{"device": KEYS, "keys": ["W"]}]}, rules={"a": {"look": "A", "devices": {PAD: "B"}}}, devices={PAD: {"mode": "own", "look": "B"}},
                   showing={"look": "B", "off": False, "at": 5.}, app={"brightness": 50, "idle_minutes": 2}, change={"spread": True, "speed": 900}, mesh={"desk": 50, "room": 500, "effects": ["desk"]},
                   regions={"R": {"on": "desk", "shape": "box", "x": 5, "y": 5, "angle": 5}, "P": {"on": "room", "shape": "polygon", "points": [[0, 0], [100, 0], [0, 100]]}})
    whole["looks"][0]["layers"][0].update(lights=[{"region": "R"}, {"group": "G"}, {"device": KEYS, "cells": [[1, 2]]}], keys={"W A": 5}, opacity=.5, when="idle", after=5)
    strip = scene.Device("strip", "Strip", "strip", 5000, 10, 1, 1, (scene.Led(0, 0, tuple((i * 100., 5.) for i in range(50))),))
    lamp = scene.Device("lamp", "Lamp", "other", 60, 60, 1, 1, (scene.Led(0, 0, ((30, 30),)),))
    devices = [scene.BLACKWIDOW_V4, scene.GOLIATHUS, strip, lamp]
    table = desk.clean(None)[0]["arrangements"]["My desk"]
    desk.fill(table, devices)
    entry = next(e for e in table["devices"] if e["id"] == "strip")
    entry.update(desk.along(table, strip, 4000, "under"))
    desk.set_end(table, strip, entry, ["back left", -20])
    whole["desk"] = {"unit": "cm", "snap": True, "current": "My desk", "arrangements": {"My desk": table, "Two": copy.deepcopy(table)}}
    now = room.starter(whole["desk"])
    now["things"] += [room.new(now, whole["desk"], kind) for kind in ("bulb", "wall strip", "table")]
    now["things"][1]["device"], now["lumens"] = "lamp", {KEYS: 50}
    whole["rooms"] = {"current": "My room", "rooms": {"My room": now}}
    assert looks.clean(json.loads(json.dumps(whole)))[1] == [], looks.clean(whole)[1]
    faulty = 0
    for new in (False, True):
        for _ in range(3000):
            raw = copy.deepcopy(whole if new else {"random": {"per_key": True, "fade": False}, **OLD})
            for _ in range(rng.randrange(1, 4)):
                worse(raw)
            told = json.dumps(raw)[:3000]
            try:
                data, problems = looks.clean(raw) if new else convert_module.convert(settings.clean(raw)[0])[::2]
            except ValueError as error:
                assert str(error) in ("There is no usable look in this file.", "This is not a file of V4 Lighting looks.", "This is not a V4 Lighting settings file."), (error, told)
                continue
            except Exception as error:
                raise AssertionError(told) from error
            faulty += bool(problems)
            try:
                saved = json.loads(json.dumps(data, allow_nan=False))
                assert looks.clean(copy.deepcopy(saved)) == (saved, []), looks.clean(copy.deepcopy(saved))[1]
                places, lifted = desk.places(saved["desk"], devices, everything=True), room.lifted(saved, devices)
                regions.lights(saved, regions.standing(places, lifted)), room.emitters(saved, devices), looks.shown(saved, [KEYS, PAD], "a", KEYS)
                assert all(math.isfinite(c) for device, place in places.values() for _, points in scene.on_desk(device, place) for point in points for c in point)
            except Exception as error:
                raise AssertionError(told) from error
    return f"{len(files)} files by hand, 6000 with random faults, {faulty} of them named"


def grip():
    raw = simple("A", desk={"arrangements": {"My desk": {"width": 1600, "depth": 800, "devices": [{"id": "a", "x": 0, "y": 0}]}}})
    store, rng = Store(folder("grip", {"looks.json": raw})), random.Random(1)
    first = core(store.data)
    for number in range(300):
        with store.edit("Move", drag="desk1") as data:
            entry = data["desk"]["arrangements"]["My desk"]["devices"][0]
            if rng.random() < .7:
                entry["x"] = number + 1
            if rng.random() < .7:
                entry["y"] = -number - 1
            entry["bends"] = [number + 1, *range(400, 400 + number % 5)]
    step, last = store.steps["done"][-1], core(store.data)
    assert len(store.steps["done"]) == 1 and len(step) < 400, f"{len(step)} characters for one drag"
    store = Store(store.path.parent)
    with store.edit("Move", drag="desk1") as data:
        data["desk"]["arrangements"]["My desk"]["devices"][0].update(x=900)
    with store.edit("Brightness of the mouse", drag="desk1") as data:  # each control of the window counts its own drags
        looks.set_device(data, "mouse", brightness=5)
    assert store.undo() == "Brightness of the mouse"
    assert store.undo() and core(store.data) == last, "two drags became one step"
    assert store.undo() and core(store.data) == first and store.undo() is None
    return f"{len(step)} characters"


def too_many():
    store = Store(folder("many", {"looks.json": simple("A", regions={f"R{i}": {"on": "desk", "shape": "box"} for i in range(100)})}))

    def more():
        with store.edit("Region") as data:
            data["regions"]["One more"] = {"on": "desk", "shape": "box"}
    assert len(store.data["regions"]) == 100 and not store.problems and "One more" in refused(more)
    return "ok"


def moved():
    from v4.core import room
    store = Store(folder("moved", {"looks.json": simple("A", desk={"current": "Old", "arrangements": {
        "Old": {"width": 1000, "depth": 700, "devices": []}, "Two": {"width": 2000, "depth": 900, "devices": []}}})}))
    with store.edit("Room") as data:
        data["rooms"] = {"current": "R", "rooms": {"R": room.starter(data["desk"])}}

    def board():
        thing = store.data["rooms"]["rooms"]["R"]["things"][0]
        return thing["desk"], thing["size"][:2]
    assert board() == ("Old", [1000, 700])
    with store.edit("Rename") as data:  # as the window does it
        data["desk"]["arrangements"] = {"New" if name == "Old" else name: one for name, one in data["desk"]["arrangements"].items()}
        data["desk"]["current"] = "New"
    assert board() == ("New", [1000, 700]), board()
    with store.edit("Delete") as data:
        del data["desk"]["arrangements"]["New"]
        data["desk"]["current"] = "Two"
    assert board() == ("Two", [2000, 900]) and store.undo() and board() == ("New", [1000, 700]) and store.undo() and board() == ("Old", [1000, 700])
    return "ok"


def differences():
    """changes.py on random data, with copies as the truth."""
    rng = random.Random(7)

    def make(depth=0):
        kind = rng.randrange(6 if depth < 3 else 4)
        if kind == 4:
            return [make(depth + 1) for _ in range(rng.randrange(5))]
        if kind == 5:
            return {rng.choice("pqrs"): make(depth + 1) for _ in range(rng.randrange(4))}
        return (rng.randrange(3, 6), rng.choice([None, True, False]), rng.choice("abc"), rng.random())[kind]

    def check(old, new, step):
        draft = copy.deepcopy(old)
        changes.apply(draft, json.loads(json.dumps(step)))
        assert draft == new, (old, new, step)
        changes.apply(draft, changes.reverse(step))
        assert draft == old, (old, new, step)
    for _ in range(20000):
        versions = [{"a": make(), "b": make()} for _ in range(2)]
        versions.append({**versions[1], "a": make()})
        if isinstance(versions[2]["b"], list):
            versions[2]["b"] = rng.sample(versions[2]["b"], len(versions[2]["b"]))
        first, then = (changes.between(*pair) for pair in zip(versions, versions[1:]))
        check(*versions[:2], first)
        check(*versions[1:], then)
        check(versions[0], versions[2], changes.merge(first, then))  # as one drag
    return "20000 times three versions"


PARTS = {f.__name__.replace("_", " "): f for f in (
    convert, same, old_file, bad, future, edit, differences, undo, restart, drag, limit, together, crash, show, rules, cycle, files,
    disk, kept, hostile, grip, too_many, moved, layers, message, speed)}

if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    failed = 0
    for name, part in PARTS.items():
        if len(sys.argv) > 1 and name.split()[0] not in sys.argv[1:]:
            continue
        if part is disk and sys.platform == "win32":
            print("SKIP  disk: only Linux can give one program a full disk")
            continue
        try:
            print(f"{name:12} PASS  {part()}", flush=True)
        except Exception:
            failed += 1
            print(f"{name:12} FAIL", flush=True)
            traceback.print_exc()
    print("Looks check:", "FAIL" if failed else "PASS")
    sys.exit(bool(failed))
