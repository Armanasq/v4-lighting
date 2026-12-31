"""The lights the user has added (network.json) and the keys of those that need one (network-keys.json).

Both are private files, see core/secrets.py. The helper process writes them, and the service what it learns about a light. A helper
goes on when its window is closed, so there can be several: whoever changes a file holds a lock from reading to writing.
"""
import hashlib
import os

from ...core import ipc, secrets
from .. import power
from ..base import ORDERS
from . import bluetooth, net

LIGHTS, KEYS = "network.json", "network-keys.json"
MOST = 4096  # LEDs of one light
LOCK = "Network"


def _text(limit):
    def check(value):
        if not isinstance(value, str) or value != net.text(value, limit):
            raise ValueError
        return value
    return check


def _number(low, high, kind=int):
    return lambda value: kind(net.number(value, low, high))


def _list(check):
    def every(value):
        if not isinstance(value, list) or not 1 <= len(value) <= 2 * MOST:
            raise ValueError
        return [check(v) for v in value]
    return every


def _address(value):
    return value if isinstance(value, str) and bluetooth.ADDRESS.fullmatch(value) else net.local(value)


def _own(value):
    """An effect of the light itself that the user wants instead of ours."""
    return {key: _number(low, 255)(value[key]) for key, low in (("effect", 1), ("speed", 1), ("brightness", 0))}


def _facts(value):
    if not isinstance(value, list) or len(value) > 20:
        raise ValueError
    return [[_text(40)(name), _text(100)(told), *map(_text(100), source[:1])] for name, told, *source in value]


def _flag(value):
    if type(value) is not bool:
        raise ValueError
    return value


def _answer(key):
    def check(value):
        if power.checked({key: value}) != {key: value}:
            raise ValueError
        return value
    return check


def _one_of(known):
    def check(value):
        if not isinstance(value, str) or value not in known:
            raise ValueError
        return value
    return check


def _point(value):
    x, y = value
    return [float(net.number(v, -1e5, 1e5)) for v in (x, y)]


FIELDS = {
    "id": _text(40), "family": _text(20), "address": _address, "port": _number(0, 65535), "name": _text(60),
    "count": _number(1, MOST), "length": _number(10, 100000),  # LEDs, and the width of them all in millimetres
}
def _guess(value):
    found = power.guesses({"guess": value})
    if not found:
        raise ValueError
    return list(found)


EXTRA = {
    "rows": _number(1, MOST), "points": _list(_point),   # a matrix, or the place of every LED
    "parts": _list(_number(0, 1 << 32)),                 # what the light itself calls them
    "zone": _number(2, 1000), "own": _own,               # points of a strip that is lit as one; see light.py
    "pieces": _flag,                                     # True: its controller can light each of these points in a color of its own
    "facts": _facts,                                     # [[name, value], ...] as the light itself told them, or with another source
    "door": _text(100), "ref": _text(100), "mode": _text(20), "tls": _flag, "zigzag": _flag,
    "gentle": _flag,                                     # True: its Bluetooth connection broke off when it was made faster, so it stays slow
    "near": _flag,                                       # True: an effect of its own that comes near our look. It runs along the strip, wherever that lies
    "density": _number(1, 2000), "spacing": _number(1, 1000, float),  # of a strip: LEDs per metre, millimetres per chip
    "volts": _answer("volts"), "amps": _answer("amps"), "watts": _answer("watts"), "plug": _flag, "sure": _number(.1, 100, float),  # what feeds a strip, see power.py
    "guess": _guess,                                     # what its user does not know of it, see power.GUESSED
    "order": _one_of(ORDERS), "chipset": _one_of(power.CHIPS),  # of a strip, as its user says. "order" is not there if red shows as red
    "universe": _number(0, 63999), "serial": _text(60), "firmware": _text(40), "sync": _number(1, 65535),
}


def clean(entry):
    """A complete, valid entry, or ValueError. Nothing in the file is trusted either."""
    if not isinstance(entry, dict):
        raise ValueError("not a light")
    result = {}
    for key, check in {**FIELDS, **EXTRA}.items():
        if key in entry:
            try:
                result[key] = check(entry[key])
            except (TypeError, ValueError) as error:
                raise ValueError(str(error) or f"wrong {key}") from None
        elif key in FIELDS:
            raise ValueError(f"no {key}")
    count = result["count"]
    if len(result.get("points", ())) not in (0, count) or count % result.get("rows", 1):
        raise ValueError("wrong number of LEDs")
    if wrong := power.clash(result.get("chipset"), result.get("volts")):  # so it is never lit
        raise ValueError(wrong)
    return result


def _read():
    """The lights in the file, and what is in there but makes no sense. A wrong answer about the supply counts as none, so that strip is dimmer."""
    found, odd = [], []
    entries = secrets.read(LIGHTS).get("lights")
    for entry in entries if isinstance(entries, list) else ():
        try:
            if isinstance(entry, dict):
                said = power.checked(entry)
                entry = {key: value for key, value in entry.items() if key not in (*power.ASKS, "plug") or key in said}
            found.append(clean(entry))
        except ValueError:
            odd.append(entry)
    return found, odd


def lights():
    return _read()[0]


def _salt():
    salt = secrets.read(LIGHTS).get("salt")
    return salt if isinstance(salt, str) and len(salt) == 32 else None


def ident(family, *parts):
    """A stable id for profiles.json that gives away neither serial number nor address: a hash with a secret, since
    all hardware addresses of a maker could be tried in minutes. Removing and adding a light keeps its place."""
    salt = _salt()
    if not salt:
        with ipc.held(LOCK):  # in the first search several families ask at once
            salt = _salt()
            if not salt:
                salt = os.urandom(16).hex()
                secrets.write(LIGHTS, {**secrets.read(LIGHTS), "salt": salt})
    return f"{family}:{hashlib.blake2b(repr(parts).encode(), key=salt.encode(), digest_size=6).hexdigest()}"


def stamp():
    return secrets.stamp(LIGHTS), secrets.stamp(KEYS)


def put(entry, at=None):
    """Add a light, or replace it where it was. `at`: a new one comes before the one that is there now."""
    entry = clean(entry)
    with ipc.held(LOCK):
        saved = lights()
        places = [i for i, old in enumerate(saved) if old["id"] == entry["id"]]
        if places:
            saved[places[0]] = entry
        else:
            saved.insert(len(saved) if at is None else at, entry)
        _save(saved)


def remove(number):
    """Forget a light, and its key if no other light needs it."""
    with ipc.held(LOCK):
        _save([entry for entry in lights() if entry["id"] != number])


def _save(entries):
    before = {entry.get("door") for entry in lights()}
    secrets.write(LIGHTS, {**secrets.read(LIGHTS), "lights": entries + _read()[1]})  # what makes no sense stays: a person may repair it
    for door in before - {entry.get("door") for entry in entries}:
        _set_key(door, None)


def key(door):
    value = secrets.read(KEYS).get(door)
    return value if isinstance(value, dict) else None


def doors():
    """{door: (address, port)} of every bridge that has a key."""
    return {door: (key.get("address"), key.get("port")) for door, key in secrets.read(KEYS).items() if isinstance(key, dict)}


def set_key(door, value):
    with ipc.held(LOCK):
        _set_key(door, value)


def _set_key(door, value):
    keys = secrets.read(KEYS)
    if keys.pop(door, None) is None and not value:
        return
    if value:
        keys[door] = value
    secrets.write(KEYS, keys)
