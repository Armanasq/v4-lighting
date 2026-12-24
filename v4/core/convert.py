"""Turns the settings of profiles.json, from before looks had layers, into looks."""
import copy

from . import looks
from .layout import KEY_AT
from .scene import BLACKWIDOW_V4, GOLIATHUS, KEY
from .settings import DEFAULTS, STYLES

KEYBOARD, MOUSEPAD = BLACKWIDOW_V4.id, GOLIATHUS.id  # the two devices there were
_USED = {"profiles", "profile", "apps", "undo", "devices", "looks", "groups", "showing", "rules", "version", "revision"}


def _base(style, p):
    """The one layer that shows what the style showed, as engine/player.py drew it."""
    layer = {"pattern": style, "colors": p["colors"], "seconds": p["seconds"]}
    if style in ("ember", "ice"):
        layer["pattern"] = "sync"
    elif style == "wave":
        layer.update(direction=p["direction"], scale=p["size"])
    elif style == "drop" and p["water"]:
        layer = {"pattern": "water", "colors": p["colors"], "speed": 23 * KEY / p["seconds"], "crests": 2 if p["echo"] else 1,
                 "thickness": p["thickness"], "decay": p["fade_time"], "edges": p["edges"], "intensity": 1.5,
                 "sharpness": .15, "background": 0}
    elif style == "drop":
        layer["echo"] = .36 if p["echo"] else 0.
    elif style == "music":  # the levels follow the sound as they did, without the engine's own help
        layer.update(gain=p["gain"], release=p["release"], attack=0., floor=0., auto_gain=0.)
    elif style == "aurora":
        layer.update(randomness=p["randomness"] / 100 if p["random_next"] else 0., per_key=float(p["per_key"]))
        if p["constant"]:
            layer.update(pattern="fixed", seed=p["constant_seed"] % 1000000)
        elif p["hold"]:
            layer.update(pattern="steps", softness=1 / 3 if p["fade"] else 0.)
        else:
            layer["pattern"] = "drift" if p["independent"] else "cycle"
    new = p.keys() - DEFAULTS[style].keys() - layer.keys() - looks._LAYER.keys() - {"id"}
    return {**layer, **{key: p[key] for key in sorted(new)}}


def _follow(place):
    where = {"keys": [KEY_AT[tuple(place)]]} if tuple(place) in KEY_AT else {"cells": [list(place)]}
    return {"pattern": "follow", "from": {"device": KEYBOARD, **where}, "label": "Mousepad follows a key"}


def _mousepad(p, used):
    """Aurora's mousepad as layers above the keys: first the one in use, then choices of the user that were
    waiting behind another mode, switched off."""
    pad, usual = p["pad"], DEFAULTS["aurora"]["pad"]
    cycle = {"pattern": "sync", "colors": pad["colors"], "seconds": pad["seconds"], "label": "Mousepad colors"}
    if pad["shuffle"]:
        cycle.update(pattern="drift", seconds=pad["seconds"] / len(pad["colors"]), randomness=1.)
    if p["constant"] or p["hold"] or p["random_next"]:  # the keys share no one color, so it showed the H key's
        shared = _follow((3, 7))
    else:
        shared = {"pattern": "sync", "colors": p["colors"], "seconds": p["seconds"], "label": "Mousepad shares the colors"}
    kinds = {"shared": shared, "key": _follow(pad["key"]), "cycle": cycle,
             "solid": {"pattern": "sync", "colors": [pad["solid"]], "label": "Mousepad color"}}
    waiting = {"key": pad["key"] != usual["key"], "solid": pad["solid"] != usual["solid"],
               "cycle": any(pad[key] != usual[key] for key in ("colors", "seconds", "shuffle"))}
    layers = [{**kinds[pad["mode"]], **({} if used else {"on": False})}]
    layers += [{**kinds[mode], "on": False} for mode, chosen in waiting.items() if chosen and mode != pad["mode"]]
    return [{**layer, "lights": [{"device": MOUSEPAD}]} for layer in layers]


def layers(style, settings, pad_used=True):
    """The layers for the settings of one of the old styles."""
    found = [_base(style, settings)]
    if style == "aurora":
        found += _mousepad(settings, pad_used)
    return looks.numbered(copy.deepcopy(found))


def original(key):
    """The layers a built-in look started with, or None if this is not one of the old styles."""
    return layers(key, DEFAULTS[key]) if key in STYLES else None


def _devices(raw, name_of, problems):
    result = {}
    for device, entry in raw.items() if isinstance(raw, dict) else ():
        if isinstance(entry, dict):
            entry = {**entry, "look": name_of(entry.get("style", ""))}
            entry.pop("style", None)
        result[device] = entry
    if not isinstance(raw, dict):
        problems.append("devices")
    return result


def convert(old, selected="sync"):
    """Looks from the settings that settings.clean() returned and the style in style.txt.

    Returns the data, the same before the last applied profile (what undo went back to) or None, and problems.
    """
    problems, own = [], [profile["name"] for profile in old["profiles"]]
    names = {key: looks.free_name(own, about[1]) for key, about in STYLES.items()}

    def name_of(target):
        return names.get(target, target) if isinstance(target, str) else target
    devices = _devices(old.get("devices", {}), name_of, problems)
    pad = devices.get(MOUSEPAD)
    pad_used = not (isinstance(pad, dict) and pad.get("mode") in ("mirror", "own"))  # then Aurora's setting was not in use

    def look(name, style, settings, **more):
        return {"name": name, **more, "original": style, "layers": layers(style, settings, pad_used)}

    def showing(style, profile):
        applied = next((p for p in old["profiles"] if p["name"] == profile), None)
        if applied and (applied["style"] != style or applied["settings"] != old[style]):
            applied = None  # it was changed after it was applied. The changes are in the look of the style
        return {"look": applied["name"] if applied else names.get(style, names["sync"]), "off": style == "off"}
    data = {"looks": [look(names[key], key, old[key], category="Classic") for key in STYLES]
            + [look(p["name"], p["style"], p["settings"], category="Mine", favorite=p["favorite"],
                    **{key: value for key, value in p.items() if key not in ("name", "style", "settings", "favorite")})
               for p in old["profiles"]],
            "showing": showing(selected, old["profile"]), "devices": devices, "app": old["app"], "desk": old["desk"],
            "rules": {app: {"look": name_of(target)} for app, target in old["apps"].items()},
            **{key: value for key, value in old.items() if key not in _USED | {"app", "desk", *STYLES}}}
    data, found = looks.clean(data)
    before, last = None, old["undo"]
    if last:
        old = {**old, last["style"]: last["settings"]}
        before = copy.deepcopy(data)
        looks.find(before, names[last["style"]])["layers"] = layers(last["style"], last["settings"], pad_used)
        before["showing"].update(showing(last["selected"], last.get("profile")))
    return data, before, problems + found
