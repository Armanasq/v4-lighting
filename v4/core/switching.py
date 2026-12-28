"""Profiles that come by themselves: "when" of a look in looks.json, with one or both of

  "only": {"name": "cpu_temperature", "above": 80}      or "below": while that is true of a signal, see signals.py
  "keys": ["Ctrl", "Alt", "P"], "hold": true            while these keys are down, or without "hold" from one press of them to the next

The keys come first, then the rule for the app in front, then a condition, of several the first in the list of profiles, and then what the user
chose. A choice by hand ends what keys switched on, and holds against a condition until that has been false and begins anew. A condition never
lights lights that are off; keys do. Lights that wear out show none of this: see Player.lasting(). Nothing of it is kept over a restart."""
from . import signals
from .layout import NAMES

STEADY = 1.  # seconds that a condition must be true, or false, to count: one that trembles around its limit doesn't switch all the time
EITHER = {"Ctrl": ("LCtrl", "RCtrl"), "Shift": ("LShift", "RShift"), "Alt": ("LAlt", "RAlt")}  # these are there twice
MOST = 4  # keys of a shortcut
ALONE = {f"F{n}" for n in range(1, 13)} | {"Prt", "Scr", "Pau", "Ins", "Menu"}  # what a shortcut may be without another key: nothing that one types


def valid(when):
    """Whether "when" of a look is one of these, for looks.py, which has seen that its numbers are finite."""
    if not isinstance(when, dict) or not when.keys() & {"only", "keys"}:
        return False
    only, keys = when.get("only"), when.get("keys")
    good = "only" not in when or (isinstance(only, dict) and isinstance(only.get("name"), str) and any(side in only for side in ("above", "below"))
                                  and all(type(only[side]) in (int, float) for side in ("above", "below") if side in only))
    return good and type(when.get("hold", False)) is bool and ("keys" not in when or (
        isinstance(keys, list) and all(isinstance(key, str) and (key in NAMES or key in EITHER) for key in keys)
        and len(set(keys)) == len(keys) <= MOST and (len(keys) > 1 or keys[:1] and keys[0] in ALONE)))


def keys(text):
    """["Ctrl", "Alt", "P"] for "ctrl + alt+p", None for nothing. Raises ValueError with the reason."""
    known = {name.casefold(): name for name in (*NAMES, *EITHER)}
    found = [part.strip() for part in text.split("+")]
    if found == [""]:
        return None
    for part in found:
        if part.casefold() not in known:
            raise ValueError(f"There is no key called {part[:20]!r}. Write it like Ctrl+Alt+P.")
    found = [known[part.casefold()] for part in found]
    if not valid({"keys": found}):
        raise ValueError(f"A shortcut has two to {MOST} different keys, or one like F9 that types nothing.")
    return found


def _down(wanted, held):
    return all(any(NAMES.get(name) in held for name in EITHER.get(key, (key,))) for key in wanted)


class Switching:
    def __init__(self):
        self.data, self.rules = None, {}  # rules: {name of a look: its "when"}, in the order of the list
        self.since, self.on, self.refused = {}, set(), set()  # since when a condition is other than it counts, those that count as true, and those the user decided against
        self.pressed, self.toggled, self.by_hand = set(), "", False

    def take(self, data):
        if data is not self.data:
            self.data, self.rules = data, {look["name"]: look["when"] for look in data["looks"] if "when" in look}
            self.on, self.refused, self.pressed = self.on & self.rules.keys(), self.refused & self.rules.keys(), self.pressed & self.rules.keys()
            self.toggled = self.toggled if self.toggled in self.rules else ""

    def signals(self):
        return {when["only"]["name"] for when in self.rules.values() if "only" in when}

    def listens(self):
        return any("keys" in when for when in self.rules.values())

    def choose(self):
        """The user chose a profile, or switched the lights off or on."""
        self.toggled, self.by_hand = "", True

    def step(self, readings, held, now):
        """(the name of the profile that comes by itself now or "", whether keys did it). `held`: the places of the keys that are down."""
        down = {name for name, when in self.rules.items() if "keys" in when and _down(when["keys"], held)}
        fresh, self.pressed = down - self.pressed, down
        size = lambda name: len(self.rules[name]["keys"])  # noqa: E731
        held_down = {name for name in down if self.rules[name].get("hold")}
        if fresh:
            name = max(sorted(fresh), key=size)  # Ctrl+Alt+Shift+P is not Ctrl+Alt+P too
            if name not in held_down:
                self.toggled = "" if self.toggled == name else name
        for name, when in self.rules.items():
            holds = "only" in when and signals.holds(when["only"], readings)
            if holds and self.by_hand:
                self.on.add(name), self.refused.add(name), self.since.pop(name, None)
            elif holds == (name in self.on):
                self.since.pop(name, None)
            elif now - self.since.setdefault(name, now) >= STEADY:
                self.on ^= {name}
                self.since.pop(name)
                if not holds:
                    self.refused.discard(name)
        self.by_hand = self.by_hand and not readings and bool(self.signals())  # else what the user chose just before the first reading would count for nothing
        by_keys = max(sorted(held_down), key=size) if held_down else self.toggled
        return by_keys or (next((name for name in self.rules if name in self.on - self.refused), "") if not self.data["showing"]["off"] else ""), bool(by_keys)
