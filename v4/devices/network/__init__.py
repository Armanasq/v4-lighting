"""Smart lights, on the local network and over Bluetooth. One module per family; see base.py. Nothing here talks to the internet.

    net.py          sockets and web requests that trust nothing
    light.py        what all families share: coming and going, rate and flash limits, test, geometry
    store.py        the lights the user has added, and their keys
    discovery.py    finding lights when the user presses Search
    manage.py       plain functions for the window: find, add, rename, test and remove a light
    __main__.py     the same functions as a process of its own, with JSON in and out
    bluetooth.py    the same for Bluetooth
    wled.py, ...    one per family: NAME, HINT, NEEDS, PORT, SOURCE, how to find it, lights() and Light,
                    and pair() if it is a bridge that needs a key

The service calls find(). It opens no connection: every light connects on its own thread when it gets a frame.
"""
import logging

from . import banlanx, homeassistant, hue, pixels, store, wled
from . import elgato, elk, govee, kasa, lifx, magichome, nanoleaf, sp6xx, twinkly, wiz, yeelight
from ..power import ASKS
from .light import _known

FAMILIES = {"banlanx": banlanx, "wled": wled, "hue": hue, "homeassistant": homeassistant, "pixels": pixels,
            "wiz": wiz, "magichome": magichome, "sp6xx": sp6xx, "elk": elk, "govee": govee, "lifx": lifx, "nanoleaf": nanoleaf, "twinkly": twinkly,
            "yeelight": yeelight, "kasa": kasa, "elgato": elgato}
CHANGES = dict.fromkeys(("own", "near", "chipset", *ASKS, "plug"))  # what can be another one while a light goes on
_running = {}   # id -> its Light
_seen = [None, []]  # stamp of the files, entries


def make(entry, key=None):
    return FAMILIES[entry["family"]].Light(entry, key or (store.key(entry["door"]) if "door" in entry else None))


def find(known, options):
    """The lights that the user has added and that are not in `known`. Lights that are off are included."""
    stamp = store.stamp()
    if stamp != _seen[0]:
        _seen[:] = stamp, store.lights()
    entries = {entry["id"]: entry for entry in _seen[1] if entry["family"] in FAMILIES}
    for number, light in list(_running.items()):
        entry = entries.get(number)
        same = entry and {**entry, **CHANGES} == {**light.entry, **CHANGES}
        if same and ("door" not in entry or light.key == (store.key(entry["door"]) or {})):  # a new key too needs a new connection
            light.take(entry)  # the light itself notices a new effect
        else:
            light.gone = True  # its next draw() ends it, and the hub asks again
            if not entry:
                _known.pop(number, None)  # added again, it is a new one
            del _running[number]
    found = []
    for number, entry in entries.items():
        if number not in known:
            try:
                _running[number] = make(entry)
                found.append(_running[number])
            except (KeyError, ValueError, TypeError) as error:
                logging.warning("Skipped a damaged %s light: %s", entry["family"], type(error).__name__)
    return found
