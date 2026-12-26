"""Import the desktop app's settings as separate, editable Studio looks."""
import bisect
import json
import math
from collections import defaultdict
from pathlib import Path

from . import convert, looks, settings
from .scene import TITAN_KEYBOARD, TITAN_REAR

CATEGORY = "Earlier"
EARLIER = "Earlier V4 Lighting"  # how an import of the earlier version is recognized, whatever it is named now
GG = "SteelSeries GG"  # likewise for GG's profiles
LAPTOP = "Keyboard and rear"
TITLES = {"Default": "Rainbow Rings", "Plain": "Amber and Blue", "Disable": "Lights Off", "Free Way": "Freeway"}
FIELD = 4188, 1037  # the keys, in the numbers GG names a wave's center in


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def timing(stops, seconds):
    """A color shift as the laptop's lights run it: (stops at the places in time where they are reached, cycle seconds).

    GG's speed is the cycle in 10 ms steps, shared out by the stops. But the report it sends holds a change of at most
    127/16 levels of a channel per step, so a change can't be shorter than that allows: red to yellow takes 33 steps,
    even when its share is 17. Seen in what GG sends to a Titan GT77HX; tests/vendor_timing_check.py has the cases."""
    stops = sorted(stops)
    speed = round(seconds * 100)
    steps = []
    for (at, color), (until, then) in zip(stops, stops[1:] + [[stops[0][0] + 100, stops[0][1]]]):
        change = max(abs((color >> shift & 255) - (then >> shift & 255)) for shift in (16, 8, 0))
        steps.append(max(int(speed * (until - at) / 100), math.ceil(change * 16 / 127)))
    total = sum(steps)
    if not total:
        return stops, seconds
    return [[100 * sum(steps[:i]) / total, color] for i, (_, color) in enumerate(stops)], total / 100


def palette(stops, count=64):
    """Sample a wrapped GG gradient for the native engine's evenly spaced palette."""
    times, colors = zip(*sorted(stops))
    times = (times[-1] - 100, *times, times[0] + 100)
    colors = (colors[-1], *colors, colors[0])
    result = []
    for step in range(count):
        pos = step * 100 / count
        index = min(bisect.bisect_right(times, pos), len(times) - 1)
        low, high = times[index - 1:index + 1]
        a, b = colors[index - 1:index + 1]
        part = (pos - low) / (high - low) if high > low else 0
        result.append(sum(round(((a >> shift) & 255) * (1 - part) + ((b >> shift) & 255) * part) << shift
                          for shift in (16, 8, 0)))
    return result


def backward(colors):
    """The palette read the other way, from the same first color."""
    return colors[:1] + colors[:0:-1]


def steel_layers(profile):
    layers = []
    for part, device in (("keyboard", TITAN_KEYBOARD), ("rear", TITAN_REAR)):
        if part not in profile:
            continue
        data = profile[part]
        groups = defaultdict(list)
        if part == "keyboard":
            assignments = [(led.column, data["lights"].get(str(led.column), [0])) for led in device.leds]
        else:
            assignments = [(col, data["lights"].get(str(round(col * 29 / (device.columns - 1))), [0]))
                           for col in range(device.columns)]
        for col, value in assignments:
            groups[tuple(value) if isinstance(value, list) else value].append([0, col])
        for value, cells in groups.items():
            zone = [{"device": device.id, "cells": cells}]
            if isinstance(value, tuple):
                layers.append(dict(pattern="sync", colors=list(value), lights=zone))
                continue
            effect = data["effects"][str(value)]
            stops, seconds = timing(effect["stops"], effect["seconds"])
            # A multiple of the number of stops, so that equally spaced colors fall exactly on a sample.
            layer = dict(pattern="sync", colors=palette(stops, 64 - 64 % len(stops)), seconds=seconds, lights=zone)
            if effect["moving"]:
                # The rear lights are one row, where a wave to both sides is rings from its middle. Rings can run inward.
                rings = effect["axis"] == 2 or part == "rear" and effect["axis"] == 0
                layer.update(pattern="radial" if rings else "wave",
                             scale=max(100, effect["scale"] / 100 * device.width))
                if rings:
                    layer.update(spread=1., reverse=float(effect["inward"]))
                    if effect["inward"]:  # the engine turns time around: every light still takes the colors in order
                        layer["colors"] = backward(layer["colors"])
                    if part == "keyboard" and "x" in effect:
                        layer.update(origin_x=min(1., max(0., effect["x"] / FIELD[0])),
                                     origin_y=min(1., max(0., effect["y"] / FIELD[1])))
                else:
                    layer["direction"] = 90 * effect["axis"] + 180 * effect["inward"]
                    layer["mirror"] = 1.
            layers.append(layer)
    if len(layers) > looks.LAYERS:
        raise ValueError(f"{len(layers)} layers exceed Studio's limit of {looks.LAYERS}")
    return layers


def add_from(store, folder):
    """Keep earlier and current looks side by side, with a single undo step."""
    folder = Path(folder)
    earlier = _read(folder / "profiles.json")
    classic, problems = settings.clean(earlier)
    candidates = [(f"{settings.STYLES[style][1]} (earlier)", f"{EARLIER}: {settings.STYLES[style][1]}", CATEGORY, "",
                   convert.layers(style, classic[style]))
                  for style in settings.STYLES if style in earlier]
    chassis = earlier.get("chassis", {"seconds": 10., "colors": [0x0300C9, 0xFF00FF, 0x0300C9, 0x00FFFF, 0x00C43E]})
    candidates.append(("Color Cycle (earlier)", f"{EARLIER}: Chassis", CATEGORY, "chassis", [{"pattern": "cycle", **chassis}]))
    if (folder / "steelseries_profiles.json").is_file():
        for name, profile in _read(folder / "steelseries_profiles.json").items():
            candidates.append((TITLES.get(name, name), f"{GG}: {name}", LAPTOP, "steel" if name == "Aurora" else "",
                               steel_layers(profile)))
    added = []
    with store.edit("Import earlier V4 Lighting and SteelSeries looks") as data:
        imported = {entry.get("legacy_source") for entry in data["looks"]}
        for name, source, category, original, layers in candidates:
            if source in imported:
                continue
            found = looks.add(data, name, layers, category=category, original=original)
            looks.find(data, found)["legacy_source"] = source
            added.append(found)
    return added, problems
