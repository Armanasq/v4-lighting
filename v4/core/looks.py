"""Looks: what the lights show, as plain data. This is the format of looks.json.

{"version": 1, "revision": 12,                       2 if a strip has "segments", "screen", "wall" or "faces", see desk.py: version 0.1.0 shows such a file and never saves it
 "looks": [{"name": "Ember", "category": "Classic", "favorite": false, "tempo": 1.0, "original": "ember",
            "layers": [layer, ...],                                from the bottom to the top
            "when": {...}}],                                       may be missing: when it comes by itself, see switching.py
 "groups": {"Movement": [{"device": "1532:0287", "keys": ["W", "A", "S", "D"]}]},
 "regions": {"Keyboard zone": {...}}, "mesh": {"desk": 50, "room": 500},     see regions.py, with "effects": ["desk", "room"] where effects follow it
 "showing": {"look": "Ember", "off": false, "at": 1766570000.0},   "at" marks every choice made by hand. "before": what showed before one of AMBIENT
 "devices": {"1532:0c02": {"mode": "own", "look": "Night", "brightness": 80}},
 "rules": {"firefox": {"look": "Night"}, "doom": {"devices": {"1532:0287": "Arena"}}},
 "app": {"brightness": 100, "idle_minutes": 0, "battery": 50, "battery_minutes": 10},     may be missing: on_battery() of the computer, in percent, and battery_minutes()
 "change": {"spread": true, "speed": 1000},      another look, on and off go through the room at so many mm/s, or all at once
 "desk": {...}, "rooms": {...}}     see desk.py and room.py

A layer: {"id": 1, "pattern": "wave", "colors": [255], "keys": {"W A S D": 16777215}, "seconds": 5,
          "label": "Sky", "on": true, "blend": "add", "opacity": 0.8, "lights": [{"group": "numpad"}]}
  id        stays with the layer when it moves or changes, so the engine can keep its waves going
  lights    where it shows. Missing: everywhere. []: nowhere. Otherwise any of {"device"}, {"group"}, {"region"},
            {"device", "keys"} and {"device", "cells": [[row, column]]} together. It masks, it doesn't squeeze. A group is a
            block of keys, one of the user's, or all devices of a kind, scene.KINDS, or what stands at a place, regions.PLACES: version
            0.1.0 does not know these two and shows such a layer nowhere
  blend     normal, add, lighten, multiply or screen
  when      "typing" marks a layer that reacts to keys, for the window to list it so: its pattern does the reacting.
            "idle" shows the layer only after "after" seconds (60) without a key or the mouse. Missing: always
  signal    a number that it follows, "follow" those that single values of it follow, and "only" one that decides whether it shows: see signals.py
  timeline  how it changes by itself or when something happens: see timelines.py
  "follow"  is the pattern that shows one light of the layers below: "from": {"device", "keys"} or
            {"device", "cells"}
  picture   of the pattern "picture": which one and how it lies, see pictures.py
  Everything else is a parameter of the pattern. What is missing is the pattern's default: never fill it in.

A device's mode: "flow" is reached by effects as it stands on the desk, "mirror" shows what the keyboard
shows at the same moment, "own" shows its own "look", which is kept in the other modes.

core does not know the patterns, so names and types are checked here and ranges by the engine. Whatever this
version does not know is kept as it is. Tempo is .25 to 4 and names are unique, ignoring case.
"""
import copy
import re
import sys

from . import desk, regions, room, scene, switching, timelines
from .layout import GROUPS
from .settings import DEFAULTS, NAME_LENGTH, STEPS, _merge

VERSION, LAYERS, MODES = 2, 16, ("flow", "mirror", "own")
AMBIENT = "Ambient"  # the category of the kinds of ambient light, engine/kinds.py, and of the user's own that were made from them
IDLE = 60  # seconds until an idle layer shows, if it doesn't say
COPIED = re.compile(r" \([a-z ]+\)( \d+)?$")  # how the names of copies for some devices end, see for_devices()
RESERVED = {"next", "off", *STEPS}  # what --select takes besides names
BLENDS = ("normal", "add", "lighten", "multiply", "screen")
CHANGE = {"spread": True, "speed": 1000}  # to the corner of a desk of 1200 x 900 in about a second
LARGEST = sys.float_info.max
ON_BATTERY = .5  # the usual one
SHOWN = {"mode": "flow", "look": "", "brightness": 100}  # a device without an entry


# Checks

def _finite(value, deep=50):
    """False for data that holds NaN, infinity or an integer beyond any float, which other programs can't read back, or lists in
    each other without end, which nothing here can copy."""
    if type(value) in (int, float):
        return -LARGEST <= value <= LARGEST
    if isinstance(value, (dict, list)):
        return deep > 0 and all(_finite(part, deep - 1) for part in (value.values() if isinstance(value, dict) else value))
    return True


def _color(value):
    return type(value) is int and 0 <= value <= 0xFFFFFF


def _number(value):
    return type(value) in (int, float) and -LARGEST <= value <= LARGEST  # false for NaN too


def _follows(value):
    """"signal" and "only" of a layer. Which names and ways there are is not checked: others may come later."""
    return (isinstance(value, dict) and _finite(value) and isinstance(value.get("name"), str) and isinstance(value.get("as", ""), str)
            and all(_number(value[key]) for key in ("low", "high", "above", "below") if key in value))


def _follow(value):
    """"follow" of a layer: {name of a value: a signal with "from" and "to"}."""
    return isinstance(value, dict) and all(_follows(one) and timelines.fits(name, one.get("from")) and timelines.fits(name, one.get("to")) for name, one in value.items())


def _colors(value):
    return isinstance(value, list) and bool(value) and all(map(_color, value))


def _overlay(value):
    return isinstance(value, dict) and all(map(_color, value.values()))


def _part(value):
    """One entry of "lights", or the light to follow."""
    if not isinstance(value, dict) or any(type(value.get(key, "")) is not str for key in ("device", "group", "region")):
        return False
    keys, cells = value.get("keys", []), value.get("cells", [])
    return (_finite(value) and isinstance(keys, list) and all(isinstance(key, str) for key in keys) and isinstance(cells, list)
            and all(isinstance(c, list) and len(c) == 2 and all(type(n) is int for n in c) for c in cells))


def _lights(value):
    return isinstance(value, list) and all(map(_part, value))


def _painted(value):
    """"paint": lights of a device with a color each, [{"device", "cells": [[row, column]], "color"}]."""
    return isinstance(value, list) and all(_part(entry) and "device" in entry and "cells" in entry
                                           and _color(entry.get("color")) for entry in value)


_WINDOW = {"on", "label", "when", "after"}  # what the engine doesn't get
_LAYER = {"pattern": lambda v: isinstance(v, str) and bool(v), "colors": _colors, "keys": _overlay, "lights": _lights,
          "from": _part, "signal": lambda v: _follows(v) and "as" in v, "only": _follows, "follow": _follow,
          "timeline": lambda v: _finite(v) and timelines.valid(v), "opacity": _number, "seconds": _number, "on": lambda v: type(v) is bool,
          "paint": _painted,
          "when": lambda v: isinstance(v, str), "after": lambda v: _number(v) and v >= 0,
          "label": lambda v: isinstance(v, str), "blend": lambda v: isinstance(v, str)}


def layer_problem(layer):
    """The field that makes a layer unusable, or None."""
    if not isinstance(layer, dict):
        return "layer"
    if "pattern" not in layer:
        return "pattern"
    return next((key for key, value in layer.items() if not _LAYER.get(key, _finite)(value)), None)


def numbered(layers):
    """Give every layer an id of its own. Those that have one keep it."""
    taken, result = set(), []
    free = max((n for n in (layer.get("id") for layer in layers) if type(n) is int and 1 <= n < 2 ** 31), default=0)
    for layer in layers:
        number = layer.get("id")
        if type(number) is not int or not 1 <= number < 2 ** 31 or number in taken:
            number = free = free + 1
        taken.add(number)
        result.append(layer if layer.get("id") == number else {**layer, "id": number})
    return result


def valid_name(name, taken=()):
    """The name to store. `taken` holds casefolded names. Raises ValueError with the reason."""
    name = name.strip() if isinstance(name, str) else ""
    if not 1 <= len(name) <= NAME_LENGTH or not name.isprintable():
        raise ValueError(f"A name needs 1 to {NAME_LENGTH} characters.")
    if name.casefold() in RESERVED:
        raise ValueError(f"{name} is a built-in name. Choose another one.")
    if name.casefold() in taken:
        raise ValueError(f"There is already one called {name}.")
    return name


def _text(value):
    return isinstance(value, str) and len(value) <= NAME_LENGTH and (value.isprintable() or not value)


def _default(value):
    return (isinstance(value, dict) and value.keys() == {"layers", "tempo"} and _number(value["tempo"]) and .25 <= value["tempo"] <= 4
            and isinstance(value["layers"], list) and len(value["layers"]) <= LAYERS and not any(map(layer_problem, value["layers"])))


def _look(entry, name, problems):
    layers = []
    for number, layer in enumerate(entry["layers"], 1):
        problem = layer_problem(layer)
        if problem:
            problems.append(f"look {name!r}, layer {number}" + (f": {problem}" if problem != "layer" else ""))
        else:
            layers.append(layer)
    if len(layers) > LAYERS:
        problems.append(f"look {name!r}, its top {len(layers) - LAYERS} layers: {LAYERS} are the most that can be shown")
    look = {"name": name, **entry, "layers": numbered(layers[:LAYERS])}
    look["name"] = name
    for key, good, usual in (("category", _text, "Mine"), ("favorite", lambda v: type(v) is bool, False),
                             ("tempo", lambda v: _number(v) and .25 <= v <= 4, 1.), ("original", _text, "")):
        if not good(look.setdefault(key, usual)):
            problems.append(f"look {name!r}: {key}")
            look[key] = usual
    if "default" in look and not _default(look["default"]):
        problems.append(f"look {name!r}: default")
        del look["default"]
    if "when" in look and not (_finite(look["when"]) and switching.valid(look["when"])):
        problems.append(f"look {name!r}: when")
        del look["when"]
    for key in look.keys() - {"name", "layers", "category", "favorite", "tempo", "original", "default"}:
        if not _finite(look[key]):
            problems.append(f"look {name!r}: {key}")
            del look[key]
    return look


def _looks(raw, problems, known):
    """Keep the good looks and report the others by name."""
    good, taken = [], set()
    known = {look["name"]: look for look in known["looks"]} if known else {}
    if not isinstance(raw, list):
        problems.append("looks")
        return good
    for number, entry in enumerate(raw, 1):
        name = entry.get("name") if isinstance(entry, dict) else None
        try:
            name = valid_name(name, taken)
            if not isinstance(entry.get("layers"), list):
                raise ValueError
        except ValueError:
            problems.append(f"look {name[:NAME_LENGTH]!r}" if isinstance(name, str) and name else f"look number {number}")
            continue
        taken.add(name.casefold())
        good.append(known[name] if known.get(name) == entry else _look(entry, name, problems))
    return good


def _named(raw, kind, valid, problems, most=sys.maxsize):
    """The good entries of {name: value}. `valid` returns the value to keep, or raises ValueError."""
    good, taken = {}, set()
    if not isinstance(raw, dict):
        problems.append(kind)
        return good
    for name, value in raw.items():
        try:
            if not (1 <= len(name) <= 255 and name.isprintable()) or name.casefold() in taken or len(good) >= most or not _finite(value):
                raise ValueError
            good[name] = valid(value, name)
            taken.add(name.casefold())
        except ValueError:
            problems.append(f"{kind} {name[:NAME_LENGTH]!r}")
    return good


def _group(value, name):
    if name in GROUPS or len(name) > NAME_LENGTH or not _lights(value) or any("group" in part or "region" in part for part in value):
        raise ValueError
    return value


def _is_target(value):
    return isinstance(value, str) and 1 <= len(value) <= NAME_LENGTH


def _rule(value, _):
    devices = value.get("devices", {}) if isinstance(value, dict) else None
    if not isinstance(devices, dict) or not all(map(_is_target, devices.values())) or not (devices or "look" in value) \
            or not _is_target(value.get("look", "-")) or not _finite(value):
        raise ValueError
    return value


def _device(value, _):
    value = {**SHOWN, **value} if isinstance(value, dict) else {}
    if value.get("mode") not in MODES or not isinstance(value["look"], str) or len(value["look"]) > NAME_LENGTH \
            or not isinstance(value.get("name", ""), str) or len(value.get("name", "")) > NAME_LENGTH \
            or not (_number(value["brightness"]) and 0 <= value["brightness"] <= 100) or not _finite(value):
        raise ValueError
    return value


def clean(raw, known=None):
    """Complete, valid data and the names of what was replaced or dropped. Looks that are the same in `known`,
    which is clean, are taken from there: with 200 looks this saves most of the time of an edit."""
    if not isinstance(raw, dict) or not isinstance(raw.get("looks"), list):
        raise ValueError("This is not a file of V4 Lighting looks.")
    problems = []
    data = {"version": 1, "revision": 1, **raw}
    for key in ("version", "revision"):
        if type(data[key]) is not int or data[key] < 1:
            data[key] = 1
    data["looks"] = _looks(raw["looks"], problems, known)
    if not data["looks"]:
        raise ValueError("There is no usable look in this file.")
    data["groups"] = _named(raw.get("groups", {}), "groups", _group, problems)
    data["regions"] = _named(raw.get("regions", {}), "regions", regions.valid, problems, regions.MOST[0])
    data["mesh"] = regions.clean_mesh(raw.get("mesh", {}), problems)
    data["devices"] = _named(raw.get("devices", {}), "devices", _device, problems)
    data["rules"] = _named(raw.get("rules", {}), "rules", _rule, problems)
    for key, usual in (("app", DEFAULTS["app"]), ("change", CHANGE)):
        found = raw.get(key, {})
        if isinstance(found, dict):
            problems += [f"{key}.{name}" for name, value in found.items() if name not in usual and not _finite(value)]
            found = {name: value for name, value in found.items() if name in usual or _finite(value)}
        data[key] = _merge(usual, found, key + ".", problems)
    data["desk"], damaged = desk.clean(raw.get("desk"))
    problems += damaged
    data["rooms"], damaged = room.clean(raw.get("rooms"), data["desk"])
    problems += damaged
    own, damaged = desk.clean_places(raw.get("places"))
    problems += damaged
    data.pop("places", None)
    if own:
        data["places"] = own
    room.walled(data)
    room.follow(data)
    desk.keep_inside(data["desk"])
    if data["version"] <= VERSION:  # version 0.1.0 drops these ways of a strip, so it must not save a file that has one. See store.NEWER
        data["version"] = 2 if own or any(entry.keys() & {"segments", "screen", "wall"} or "faces" in entry.get("run", {}) for now in data["desk"]["arrangements"].values() for entry in now["devices"]) else 1
    showing = raw.get("showing", {})
    if not isinstance(showing, dict) or not _finite(showing):
        problems.append("showing")
        showing = {}
    data["showing"] = {"off": False, "at": 0., **showing}
    if type(data["showing"]["off"]) is not bool or not _number(data["showing"]["at"]):
        problems.append("showing")
        data["showing"].update(off=False, at=0.)
    if type(data["showing"].get("before", "")) is not str:
        problems.append("showing.before")
        del data["showing"]["before"]
    look = find(data, data["showing"].get("look"))
    if not look and "look" in showing:
        problems.append("showing.look")
    data["showing"]["look"] = (look or data["looks"][0])["name"]
    if "saver" in raw:
        from . import savers  # not above: it brings NumPy, which most programs that read this file do without
        data["saver"], fine = savers.clean(raw["saver"] if _finite(raw["saver"]) else {})
        fine = fine and _finite(raw["saver"])
        problems += [] if fine else ["saver"]
    known = {"version", "revision", "looks", "groups", "regions", "mesh", "devices", "rules", "app", "change", "desk", "rooms", "places", "showing", "saver"}
    for key in raw.keys() - known:
        if not _finite(raw[key]):
            problems.append(key)
            del data[key]
    said = data.get("lights", {})  # what the drivers are told, by name. Each reads its own part and trusts only that it is one
    good = {name: options for name, options in said.items() if isinstance(options, dict)} if isinstance(said, dict) else {}
    if good != said:
        problems += [f"lights.{name}" for name in said if name not in good] if isinstance(said, dict) else ["lights"]
        data["lights"] = good
    return data, problems


# Finding

def find(data, name):
    """The look of this name, ignoring case, or None."""
    name = name.strip().casefold() if isinstance(name, str) else None
    return next((look for look in data["looks"] if look["name"].casefold() == name), None)


def layer(look, number):
    return next((entry for entry in look["layers"] if entry["id"] == number), None)


def free_name(names, name):
    """The name itself, or with a number if one of `names` is the same. A copy of "Fire 2" is "Fire 3" while "Fire" is there;
    a number that is no count of copies, as in "Zone 51", stays."""
    taken, base, number = {n.casefold() for n in names} | RESERVED, name, 2
    counted = re.sub(r" \d+$", "", name)
    if counted.casefold() in taken:
        base = counted
    while name.casefold() in taken:
        end = f" {number}"
        name, number = base[:NAME_LENGTH - len(end)].rstrip() + end, number + 1
    return name


def in_order(data):
    """Looks as shown and stepped through: favorites first, each part in the user's order."""
    return sorted(data["looks"], key=lambda look: not look["favorite"])


def singles(data):
    """{name: device id} of the looks that for_devices() made for one device or some, and that they still use or keep for later. They are no choice for
    all devices, unless the user made one a favorite."""
    used = {entry["look"].casefold(): id for id, entry in data["devices"].items()}
    return {look["name"]: used[look["name"].casefold()] for look in data["looks"]
            if look["name"].casefold() in used and not look["favorite"] and COPIED.search(look["name"])}


def neighbor(data, step):
    """The look after (1) or before (-1) the one showing, among the favorites if there are several. Not those of single devices, unless there is nothing else."""
    alone = singles(data)
    ring = [look for look in data["looks"] if look["favorite"]]
    ring = ring if len(ring) > 1 else [look for look in data["looks"] if look["name"] not in alone] or data["looks"]
    place = next((i for i, look in enumerate(ring) if look["name"] == data["showing"]["look"]), -1 if step > 0 else 0)
    return ring[(place + step) % len(ring)]["name"]


def dangling(data):
    """What points to a look that is gone, for the window to show: [("rule" or "device", app or id, look name)]."""
    found = [("rule", app, name) for app, rule in data["rules"].items()
             for name in (rule.get("look"), *rule.get("devices", {}).values()) if name and not find(data, name)]
    return found + [("device", device, entry["look"]) for device, entry in data["devices"].items()
                    if entry["mode"] == "own" and not find(data, entry["look"])]


def on_battery(data):
    """How bright the lights are while the computer runs on its battery, 0 to 1 of what they are else. "battery" in "app" of the file, in percent."""
    percent = data["app"].get("battery")
    return percent / 100 if type(percent) in (int, float) and 0 <= percent <= 100 else ON_BATTERY


def rule_for(data, app):
    return next((rule for name, rule in data["rules"].items() if name.casefold() == app.casefold()), {}) if app else {}


def shown(data, devices, app="", main=None, by=""):
    """What each of `devices` (ids) shows while `app` is in front: {id: (look or None, mode, brightness 0 to 1)}.
    `by`: the look that comes by itself, see switching.py. It stands in for the one the user chose, also when the lights are off.

    A rule for a device comes first, then the device's own look, then the rule for the desk, then the look the
    user chose. One that is gone counts as not set. None is a released device. `main` is the keyboard that
    mirroring devices show; without it they flow. App "" is for no rule, and for a choice made by hand.

    A look with "whole_desk" takes every device, also one with its own look, except those that the user set
    on their own or mirroring while it showed: "apart" in "showing".
    """
    rule = rule_for(data, app)
    now = find(data, rule.get("look")) or find(data, by) or (None if data["showing"]["off"] else find(data, data["showing"]["look"]))
    whole, apart = bool(now) and now.get("whole_desk") is True, _apart(data)
    result = {}
    for device in sorted(devices, key=lambda d: d != main):  # the main one first, as others may show the same
        entry = data["devices"].get(device, SHOWN)
        look, mode = find(data, rule.get("devices", {}).get(device)), entry["mode"]
        if look:
            mode = "own"
        elif whole and device not in apart:
            look, mode = now, "flow"
        elif mode == "own":
            look = find(data, entry["look"]) if now else None
            mode = "own" if look or not now else "flow"
            look = look or now
        elif mode == "mirror" and main in result:
            look = result[main][0]
        else:
            look, mode = now, "flow"
        result[device] = look, mode, data["app"]["brightness"] / 100 * entry["brightness"] / 100
    return result


def _apart(data):
    """The devices that left the whole-desk look."""
    apart = data["showing"].get("apart")
    return apart if isinstance(apart, list) else []


def battery_minutes(data):
    """After how many minutes without a key or the mouse the lights on a battery go off, 0 for never."""
    minutes = data["app"].get("battery_minutes", 10)
    return minutes if type(minutes) in (int, float) and 0 <= minutes <= 240 else 10


def drawable(data, look, idle=0., found=None):
    """What the engine gets: the tempo and the layers to show after `idle` seconds without a key or the mouse,
    with the user's groups and regions replaced by their lights. `found` is regions.lights(), and a region that is not
    in there has none. It changes only with the data and as time passes wakes()."""
    layers = []
    for entry in look["layers"]:
        if not entry.get("on", True) or entry.get("when") == "idle" and idle < entry.get("after", IDLE):
            continue
        if "lights" in entry:
            entry = {**entry, "lights": [part for one in entry["lights"] for part in _spelled(data, one, found or {})]}
        layers.append({key: value for key, value in entry.items() if key not in _WINDOW})
    return {"tempo": look["tempo"], "layers": layers}


def wakes(look):
    """The idle times in seconds at which drawable() changes."""
    return sorted({entry.get("after", IDLE) for entry in look["layers"] if entry.get("when") == "idle" and entry.get("on", True)})


def _spelled(data, part, found):
    """An entry of "lights" without places and the user's groups and regions. Such a group or region on one device is its part there."""
    place = "region" not in part and part.get("group") in regions.PLACES and part["group"] not in data["groups"]
    if place and found is None or "region" not in part and not place and (part.get("group", "main") in GROUPS or part["group"] in scene.KINDS and part["group"] not in data["groups"]):
        return [part]
    lights = found.get(part["region"], []) if "region" in part else found.get(("place", part["group"]), []) if place else data["groups"].get(part["group"], [])
    if "device" not in part:
        return lights
    return [{**one, "device": part["device"]} for one in lights if one.get("device", part["device"]) == part["device"]]


# Changing. These work on the data given by Store.edit(), which checks and saves it.

def _place(data, look):
    return next(i for i, entry in enumerate(data["looks"]) if entry is look)


def _required(data, name):
    look = find(data, name)
    if not look:
        raise ValueError(f"There is no look called {name}.")
    return look


# A look remembers its effects and tempo from before their first change, under "default", so that it can be reset.

def _start(look):
    return {"layers": copy.deepcopy(look["layers"]), "tempo": look["tempo"]}


def _renamed(start, names):
    """A copy of what _start() gave with these new names of regions."""
    start = copy.deepcopy(start)
    for entry in start["layers"]:
        for part in entry.get("lights", ()):
            if part.get("region") in names:
                part["region"] = names[part["region"]]
    return start


def keep_defaults(before, data):
    """After an edit: give every look whose effects or tempo changed for the first time what it had before."""
    known = {look["name"]: look for look in before["looks"]}
    old_names, new_names = list(before.get("regions", {})), list(data.get("regions", {}))
    # a region under a new name is no change that a reset should take back: what looks go back to is renamed with them
    names = {a: b for a, b in zip(old_names, new_names) if a != b} if len(old_names) == len(new_names) else {}
    for number, look in enumerate(data["looks"]):
        old = known.get(look["name"])
        if "default" in look:
            if names and _renamed(look["default"], names) != look["default"]:  # not in place: an unchanged look is also in `before`
                data["looks"][number] = {**look, "default": _renamed(look["default"], names)}
        elif old is not None and old is not look:  # an unchanged look is the same object, and 200 of them are not worth a copy each
            if names or old["layers"] != look["layers"] or old["tempo"] != look["tempo"]:
                start = _renamed(_start(old), names)
                if start != {"layers": look["layers"], "tempo": look["tempo"]}:
                    look["default"] = start


def _came(look):
    """What a reset gives: for a look that came with the app how it came, for others what they were before their first change. That is not enough
    for the former: one may have been changed before looks remembered it, or came with settings of an older version."""
    from . import convert  # which needs this module
    if look["category"] == "Classic" and look["original"] in convert.STYLES:  # a copy is in "Mine"
        return {"layers": convert.original(look["original"]), "tempo": 1.}
    return look.get("default") or _start(look)


def changed(look):
    """Whether reset() would change anything."""
    return _came(look) != _start(look)


def reset(data, name):
    """Give a look the effects and tempo back that it came with, see _came()."""
    look = _required(data, name)
    look.update(copy.deepcopy(_came(look)))


def add(data, name, layers, category="Mine", original="", place=None):
    """Add a look under this name or the next free one. Returns the name."""
    name = free_name([look["name"] for look in data["looks"]], valid_name(name))
    look = {"name": name, "category": category, "favorite": False, "tempo": 1., "original": original,
            "layers": numbered(copy.deepcopy(layers))}
    data["looks"].insert(len(data["looks"]) if place is None else place, look)
    return name


# What ties a look to the vendor profile or the old file it was imported from. A copy that kept it would be updated in
# place of the original by the next refresh, and a copy with its "original" would hand the Titan to SteelSeries GG.
_IMPORTED = ("vendor_key", "vendor_baseline", "vendor_note", "legacy_source")


def _own_copy(look):
    copied = copy.deepcopy(look)
    if "vendor_key" in copied:
        copied["original"] = ""
    for key in (*_IMPORTED, "default", "when"):  # a copy is reset to how it was when it was made, and one that came in a file never shows by itself
        copied.pop(key, None)
    return copied


def duplicate(data, name):
    """Add an independent copy right after the look. Returns its name."""
    look = _required(data, name)
    copied = {**_own_copy(look), "favorite": False, "category": "Mine",
              "name": free_name([entry["name"] for entry in data["looks"]], look["name"])}
    data["looks"].insert(_place(data, look) + 1, copied)
    return copied["name"]


def rename(data, name, new):
    """Rename a look, wherever it is used. Returns the name as stored."""
    look = _required(data, name)
    old = look["name"]
    new = valid_name(new, {entry["name"].casefold() for entry in data["looks"] if entry is not look})
    users = [(data["showing"], "look"), (data["showing"], "before"), *((entry, "look") for entry in data["devices"].values())]
    for rule in data["rules"].values():
        users += [(rule, "look"), *((rule.get("devices", {}), device) for device in rule.get("devices", {}))]
    for user, key in users:
        if user.get(key, "").casefold() == old.casefold():
            user[key] = new
    look["name"] = new
    look.pop("tried", None)
    return new


def delete(data, name):
    """Remove a look. Devices that showed it go with the desk again. Rules that name it keep doing so, and dangling() lists them."""
    look = _required(data, name)
    if len(data["looks"]) == 1:
        raise ValueError("The last look can't be deleted.")
    place = _place(data, look)
    del data["looks"][place]
    if data["showing"]["look"] == look["name"]:
        data["showing"]["look"] = data["looks"][min(place, len(data["looks"]) - 1)]["name"]
        data["showing"].pop("apart", None)
    for entry in data["devices"].values():
        if entry["look"].casefold() == look["name"].casefold():
            entry.update(look="", mode="flow" if entry["mode"] == "own" else entry["mode"])


def for_devices(data, name, kind):
    """A copy of a look for some devices only, so that what is changed there changes nothing elsewhere. `kind`: what they are. Returns its name."""
    look = _required(data, name)
    copied, end = duplicate(data, name), f" ({kind})"
    base = COPIED.sub("", look["name"])[:NAME_LENGTH - len(end)].rstrip()
    new = rename(data, copied, free_name([entry["name"] for entry in data["looks"] if entry["name"] != copied], base + end))
    find(data, new).pop("whole_desk", None)
    find(data, new)["tried"] = True
    return new


def tidy(data, name):
    """Remove a look that only came because somebody looked at it ("tried"), if it was never changed and nothing uses it."""
    look = find(data, name)
    if not look or not look.get("tried") or look["favorite"] or "default" in look or "when" in look or len(data["looks"]) == 1:
        return
    used = [data["showing"]["look"], data["showing"].get("before"), *(entry["look"] for entry in data["devices"].values() if entry["mode"] == "own")]
    for rule in data["rules"].values():
        used += [rule.get("look"), *rule.get("devices", {}).values()]
    if look["name"].casefold() not in {str(one).casefold() for one in used}:
        delete(data, look["name"])


def add_layer(look, entry, place=None):
    """Put a layer on top, or at this place from the bottom. Returns its id."""
    if len(look["layers"]) >= LAYERS:
        raise ValueError(f"A look has at most {LAYERS} layers.")
    number = max((existing["id"] for existing in look["layers"]), default=0) + 1
    look["layers"].insert(len(look["layers"]) if place is None else place, {**copy.deepcopy(entry), "id": number})
    return number


PAINTED = "Custom colors"  # the layer that holds the colors the user gave single lights


def painted(look, device):
    """{(row, column): color} of the lights of this device that have a color of their own."""
    return {tuple(cell): entry["color"] for layer in look["layers"] for entry in layer.get("paint", ())
            if entry["device"] == device for cell in entry["cells"]}


def paint(look, device, cells, color):
    """Give these lights a color of their own, or with None take it away. One "Key Map" layer holds them all, and it
    goes once none is left. Returns that layer, or None."""
    layer = next((entry for entry in look["layers"] if "paint" in entry), None)
    if layer is None:
        if color is None:
            return None
        number = add_layer(look, {"pattern": "map", "label": PAINTED, "paint": [], "lights": []})
        layer = next(entry for entry in look["layers"] if entry["id"] == number)
    colors = {(entry["device"], tuple(cell)): entry["color"] for entry in layer["paint"] for cell in entry["cells"]}
    for cell in map(tuple, cells):
        if color is None:
            colors.pop((device, cell), None)
        else:
            colors[device, cell] = color
    grouped = {}
    for (name, cell), shade in sorted(colors.items()):
        grouped.setdefault((name, shade), []).append(list(cell))
    layer["paint"] = [{"device": name, "cells": found, "color": shade} for (name, shade), found in grouped.items()]
    layer["lights"] = [{"device": name, "cells": sorted(list(cell) for other, cell in colors if other == name)}
                       for name in sorted({name for name, _ in colors})]
    if colors:
        return layer
    look["layers"].remove(layer)
    return None


def show(data, name):
    look, now = _required(data, name), find(data, data["showing"]["look"])
    name = look["name"]
    if look["category"] != AMBIENT:
        data["showing"].pop("before", None)
    elif now and now["category"] != AMBIENT:  # from one kind of ambient light to the next it stays
        data["showing"]["before"] = now["name"]
    if name != data["showing"]["look"] or not data["showing"]["off"]:  # not when the same one is only switched on again
        data["showing"].pop("apart", None)  # choosing a whole-desk look takes every device again
    data["showing"].update(look=name, off=False)


def set_device(data, device, **changes):
    """Change the mode, look or brightness of one device."""
    data["devices"][device] = {**SHOWN, **data["devices"].get(device, {}), **changes}
    look = find(data, data["showing"]["look"])
    if "mode" in changes and look and look.get("whole_desk") is True:
        apart = [one for one in _apart(data) if one != device]
        data["showing"]["apart"] = apart + [device] * (changes["mode"] != "flow")


# Files

def exported(data, names):
    """The content of a file with these looks. Groups are spelled out, so it works on any computer. Regions belong to one desk
    or room, so what shows only in some shows everywhere in the file."""
    looks = copy.deepcopy([_required(data, name) for name in names])
    for look in looks:
        look.pop("default", None), look.pop("when", None)
        for entry in look["layers"]:
            if "lights" in entry:
                rest = [part for part in entry["lights"] if "region" not in part]
                if entry["lights"] and not rest:
                    del entry["lights"]
                else:
                    entry["lights"] = [part for one in rest for part in _spelled(data, one, None)]  # a place is one on any desk
    return {"version": 1, "looks": looks}


def bring_in(data, looks):
    """Add looks from a file, under free names. Returns the names."""
    names = []
    for look in looks:
        names.append(free_name([entry["name"] for entry in data["looks"]], look["name"]))
        data["looks"].append({**_own_copy(look), "name": names[-1]})
    return names
