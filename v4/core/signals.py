"""Signals: named numbers that a layer of a look can follow, such as the load of the processor or the progress of a program.

A reading is {name: {"value": 37.5, "low": 0, "high": 100, "label": "Processor load", "unit": "%"}}, and what gives no reading is not in it.
Those of the computer are in COMPUTER, and one for each temperature, fan and pump that it has, with a name that begins
with HARDWARE; system/sensors.py reads them all. Those of games are in GAMES, see service/games.py. Other programs set their own, see
service/programs.py.

A layer in looks.json can have, see looks.py:
  "signal": {"name": "cpu", "as": "bar", "low": 0, "high": 100}      low and high: where it is empty and full, if not where the signal says
     bar       of the lights it is on, only those from the left up to there, by where they lie on the desk
     strength  that share of its strength
     color     the one color that lies there between the first of its colors and the last
  "only": {"name": "cpu_temperature", "above": 80}      or "below": it shows only while that is true
  "follow": {"scale": {"name": "cpu", "low": 0, "high": 100, "from": 50, "to": 400}, "color 1": {...}}      what goes from one value to another with a
             signal: "opacity", any parameter of the pattern, or a color, as core/timelines.py names them. Without a reading the layer keeps its own
A layer whose signal gives no reading does not show: nobody knows what it should say. An "as" of a newer version changes nothing.
"""
import re

from . import timelines
from .color import gradient

COMPUTER = {  # name: label, unit, and what an empty and a full bar mean if the layer does not say
    "cpu": ("Processor load", "%", 0, 100), "memory": ("Memory use", "%", 0, 100), "cpu_temperature": ("Processor temperature", "°C", 30, 100),
    "gpu": ("Graphics load", "%", 0, 100), "gpu_temperature": ("Graphics temperature", "°C", 30, 100),
    "network": ("Network rate", "Mbit/s", 0, 100), "battery": ("Battery level", "%", 0, 100),
    "hour": ("Time of day", "h", 0, 24), "fullscreen": ("A window fills the screen", "", 0, 1)}
HARDWARE = "hw."
ENDS = {"°C": (30, 100), "rpm": (0, 3000)}  # what an empty and a full bar mean for those, by unit; 0 and 100 for other units
GAMES = {  # as COMPUTER. There is a reading only while the game sends it
    "cs2_health": ("Counter-Strike 2 health", "", 0, 100), "cs2_armor": ("Counter-Strike 2 armor", "", 0, 100),
    "cs2_ammo": ("Counter-Strike 2 ammunition", "%", 0, 100), "cs2_bomb": ("Counter-Strike 2 bomb planted", "", 0, 1),
    "cs2_round": ("Counter-Strike 2 round: 1 buy, 2 live, 3 over", "", 1, 3), "cs2_flash": ("Counter-Strike 2 flash", "%", 0, 100),
    "dota_health": ("Dota 2 health", "%", 0, 100), "dota_mana": ("Dota 2 mana", "%", 0, 100), "dota_alive": ("Dota 2 hero alive", "", 0, 1)}
KNOWN = {**COMPUTER, **GAMES}  # the signals whose names and ranges the app knows without a reading
NAME = re.compile(r"[a-z0-9][a-z0-9_.-]{0,39}")  # of a signal or an event of a program
WAYS = "bar", "strength", "color"
STEPS = {"bar": 200, "strength": 20, "color": 20, "value": 100}  # so many that a value that only trembles changes nothing

FINE = {"hour": 288}  # one that does not tremble may have more: a day in parts of five minutes, so that nobody sees a light change its color


def hardware(name):
    return name.startswith(HARDWARE)


def computer(name):
    """Whether the computer itself says this signal, so that no program may."""
    return name in COMPUTER or hardware(name)


def reading(name, value, about=None):
    """`about`: (label, unit) of a temperature or speed, see system/sensors.py."""
    label, unit, low, high = KNOWN[name] if name in KNOWN else (*about, *ENDS.get(about[1], (0, 100)))
    return {"value": value, "low": low, "high": high, "label": label, "unit": unit}


def follows(layer):
    """Whether a layer depends on a signal, an event or the time since it began: nothing for a light that wears out."""
    return any(key in layer for key in ("signal", "only", "follow", "timeline"))


def used(layers):
    """The names of all signals that these layers need."""
    on = [layer for layer in layers if layer.get("on", True)]
    return {layer[key]["name"] for layer in on for key in ("signal", "only") if key in layer} | {
        one["name"] for layer in on for one in layer.get("follow", {}).values()}


def holds(only, readings):
    """Whether {"name", "above" or "below"} is true now."""
    now = readings.get(only["name"])
    return bool(now) and only.get("below", float("inf")) > now["value"] > only.get("above", -float("inf"))


def share_of(signal, now, steps):
    """How full a signal is, 0 to 1, with its reading `now`."""
    low, high = signal.get("low", now["low"]), signal.get("high", now["high"])
    steps = max(steps, FINE.get(signal["name"], 0))
    share = (now["value"] - low) / (high - low) if high != low else float(now["value"] >= high)  # high below low: it runs the other way
    return round(min(max(share, 0.), 1.) * steps) / steps


def values(layer, readings):
    """{name: value} of what "follow" of a layer says now."""
    return {name: timelines.between(one["from"], one["to"], share_of(one, readings[one["name"]], STEPS["value"]), timelines.is_color(name))
            for name, one in layer.get("follow", {}).items() if readings.get(one["name"])}


def level(layer, readings):
    """None if the layer does not show now, or how full its signal is, 0 to 1. 1 for a layer that follows none."""
    only, signal = layer.get("only"), layer.get("signal")
    if only and not holds(only, readings):
        return None
    if not signal or signal["as"] not in WAYS:
        return 1.
    now = readings.get(signal["name"])
    return share_of(signal, now, STEPS[signal["as"]]) if now else None


def drawn(layer, share, usual, bar):
    """What the engine gets of a layer that shows, `share` from level(). `usual`: the colors of its pattern. bar(layer, share): the "lights" of a bar."""
    way = layer["signal"]["as"] if "signal" in layer else None
    layer = {key: value for key, value in layer.items() if key not in ("signal", "only", "follow", "timeline")}
    if way == "strength":
        layer["opacity"] = layer.get("opacity", 1.) * share
    elif way == "color":
        layer["colors"] = [int.from_bytes(bytes(gradient(layer.get("colors") or usual, share)), "big")]
    elif way == "bar":
        layer["lights"] = bar(layer, share)
    return layer
