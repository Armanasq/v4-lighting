"""What a window needs to find, add, name, test and remove lights: plain functions with plain data in and out.

Every function returns a new dict with "lights" (all that are added), "network" (where search() looks) and
"families", plus what it did: "found", "added" or "tested". A problem is a ValueError with a text for the user, or an
OSError if the light can't be reached. They take up to a few seconds, so never call them on the thread of a window;
__main__.py offers them as a process. The service notices each change by itself.

A light: id, family, kind ("strip" can be laid out in core/desk.py, "other" can't), name, address, count, rows,
length (millimetres), proof (how well this family is tested), own (the effect of its own that it runs, see play()) and
supply (what its user said about what feeds it, or None if that is not theirs to say, see feed()), measured (whether somebody told
its length, which else is only assumed) and facts, [[name, value, source], ...]: only what the light told, or how it was assumed.
near (None if its family can't): whether it shows an effect of its own that comes near our look, which is smoother than frames.
density (LEDs per metre), spacing (millimetres per chip): what the user entered in adjust(), or None; leds and chips follow.
chipset, order (one of base.ORDERS): the same from setup(), or None; asks: which questions only the user of a strip can answer, see _asks().

A strip is not lit before its user has described it: add(..., setup=True) then returns "setup", the same as a light, and adds nothing. setup()
adds it with the answers, test() shows colors on it before that, and cancel() forgets it. Until then it is only in a private file that ends
with the session.

"needs" of a family names what add() wants from the user:

    family     needs
    wled       address
    banlanx    nothing: search() gives the name that add() takes as its address
    pixels     address, mode ("ddp", "sacn" or "artnet"), count (LEDs) and, if they differ from the usual: rows, zigzag
               (every second row runs backwards), universe (the first one), length (millimetres)
    hue        address, button (the user presses the one on the bridge, then calls add() within 30 seconds)
    homeassistant  address, token (a long-lived access token of the user)

A bridge has many lights: add() connects to it and returns "choose", a list of its lights, and choose() adds some.
Later add() lists them again without the button or token. "bridges" names those that have a key: family, address, port;
forget() removes one with all its lights.
"""
import json
import threading
import time

from ...core import desk, ipc
from .. import power
from ..base import ORDERS
from ..products import families
from . import FAMILIES, discovery, light, make, net, store

PATIENCE = 8    # seconds for which a removed light may still be given back before its key is ended
DRAFT = "setup"  # in ipc.RUNTIME: the strip that is being set up
SAID = "entered by you"


def _asks(entry):
    """What only its user can say about a strip on a supply of theirs: "leds" (and how many one chip lights), "chipset", "supply" and "order", that of
    its colors. Only what changes something here."""
    module, told = FAMILIES[entry["family"]], {fact[0] for fact in entry.get("facts", ())}
    if light.place(entry).kind != "strip" or light.feeds(entry, module.Light.feed) != "user":
        return []
    shy = families().get(entry["family"], {}).get("keeps", module.Light.keeps)  # then its test shows only green, and nobody could tell the order
    asks = {"leds": "zone" in entry, "chipset": (entry["count"] > 1 or entry.get("pieces")) and "LED chip" not in told, "supply": True, "order": not shy}
    return [what for what, asked in asks.items() if asked]


def _shown(entry):
    module, strip = FAMILIES[entry["family"]], light.place(entry).kind == "strip"
    fed = light.supply(entry) if light.feeds(entry, module.Light.feed) == "user" else None
    facts = [[name, value, *(source or [module.SOURCE])] for name, value, *source in entry.get("facts", ())]
    if strip and not any(fact[0] == "Length" for fact in facts):
        facts.append(["Length", f"{entry['length'] / 1000:.2f} m", module.SIZE])
    facts += [[name, entry[key], SAID] for key, name in (("chipset", "LED chip"), ("order", "Colors are sent as")) if key in entry]
    return {**{key: entry[key] for key in ("id", "family", "name", "count", "length")},
            "address": "Bluetooth" if hasattr(module, "nearby") else entry["address"], "own": entry.get("own"), "proof": module.Light.proof,
            "near": entry.get("near", False) if module.Light.like is not light.NetworkLight.like else None,
            "runs": module.most(entry["zone"]) if entry.get("pieces") else None,
            "supply": power.checked(entry) if fed else None, "tells": fed.tells() if fed else "", "odd": fed.odd if fed else [], "measured": light.measured(entry),
            "density": entry.get("density"), "spacing": entry.get("spacing"), "chipset": entry.get("chipset"), "order": entry.get("order"), "guess": entry.get("guess", []), "asks": _asks(entry),
            "leds": round(entry["length"] * entry["density"] / 1000) if "density" in entry else None,
            "chips": round(entry["length"] / entry["spacing"]) if "spacing" in entry else None,
            "rows": entry.get("rows", 1), "kind": "strip" if strip else "other", "facts": facts}


def _entry(number):
    for entry in store.lights():
        if entry["id"] == number:
            return entry
    raise ValueError("This light has been removed")


def _draft(number):
    """The strip that add() has found and that nobody has set up yet. The file is trusted no more than any other."""
    try:
        entry = store.clean(json.loads((ipc.RUNTIME / DRAFT).read_text(encoding="utf-8")))
    except (OSError, ValueError, RecursionError):
        entry = {}
    if not entry or entry["id"] != number or entry["family"] not in FAMILIES:
        raise ValueError("Its setup has ended. Add it once more")
    return entry


def lights():
    return {"bridges": [{"family": door.partition(":")[0], "address": address, "port": port} for door, (address, port) in store.doors().items()],
            "lights": [_shown(entry) for entry in store.lights() if entry["family"] in FAMILIES],
            "network": ", ".join(str(network) for *_, network in discovery.networks()),
            "families": {family: {"name": module.NAME, "hint": module.HINT, "needs": list(module.NEEDS), "proof": module.Light.proof,
                                  "strip": (families().get(family, {}).get("power") or module.Light.feed) == "user",
                                  "warning": getattr(module, "WARNING", ""), "effects": list(getattr(module, "EFFECTS", ()))}
                         for family, module in FAMILIES.items()}}


def search():
    """Ask the local network and listen on Bluetooth, for three seconds. "found": family, kind, name, address, port,
    added and the "ids" of what is added there; "problem" if a part of it was not possible."""
    result, found, problem, threads = [], [], [], []

    def look(family, nearby):
        try:
            found.extend({"port": 0, **item, "family": family} for item in nearby(3))
        except OSError as error:
            problem.append(str(error))
    for family, module in FAMILIES.items():
        if hasattr(module, "nearby"):
            threads.append(threading.Thread(target=look, args=(family, module.nearby), daemon=True))
            threads[-1].start()
    found += discovery.search(FAMILIES)
    for thread in threads:
        thread.join(10)
    for item in found:
        family, address, port = item["family"], item["address"], item["port"]
        door, number = f"{family}:{item['serial']}", item["serial"] and store.ident(family, item["serial"])
        known = [entry for entry in store.lights() if entry["id"] == number or entry.get("door") == door]
        # The router gave it a new address. Only where it can't give a key to a stranger: a Hue bridge must also show its certificate.
        for entry in known if port else ():
            if (entry["address"], entry["port"]) != (address, port):
                store.put({**entry, "address": address, "port": port})
        if port and door in store.doors():
            store.set_key(door, {**store.key(door), "address": address, "port": port})
        result.append({"family": family, "kind": FAMILIES[family].NAME, "name": item["name"] or FAMILIES[family].NAME,
                       "address": address, "port": port, "added": bool(known), "ids": [entry["id"] for entry in known]})
    return {**lights(), "problem": "; ".join(dict.fromkeys(problem)), "found": sorted(result, key=lambda item: (item["name"].lower(), item["address"]))}


def _bridge(family, address, port, token=""):
    """All lights of a bridge. Pairs with it if there is no key yet or a new token."""
    module, address = FAMILIES[family], net.local(address)
    port = int(net.number(port or module.PORT, 1, 65535))
    door = next((door for door, place in store.doors().items() if door.startswith(family + ":") and place == (address, port)), None)
    if token or not door:
        door, key = module.pair(address, port, token)
        store.set_key(door, {**key, "address": address, "port": port})
        for entry in store.lights():  # it has moved, and its lights with it
            if entry.get("door") == door and (entry["address"], entry["port"]) != (address, port):
                store.put({**entry, "address": address, "port": port})
    return module.lights(address, port, door, store.key(door))


def choose(family, address, ids, port=None):
    """Add some of the lights that add() listed for a bridge."""
    if not hasattr(FAMILIES.get(family), "pair"):
        raise ValueError("This is not a bridge")
    chosen, old = [entry for entry in _bridge(family, address, port) if entry["id"] in ids], {e["id"]: e for e in store.lights()}
    refused = [entry.pop("refused", "") for entry in chosen]
    if any(refused):
        raise net.Refused(next(filter(None, refused)))
    for entry in chosen:
        store.put({**entry, "name": old.get(entry["id"], entry)["name"]})
    return {**lights(), "added": [entry["id"] for entry in chosen]}


def add(family, address, port=None, setup=False, **layout):
    """Talk to a light for the first time: one from search(), or any address of the local network. The address of a
    Bluetooth light is private, so search() gives a name for it that works here. `setup`: a strip waits for setup() before it is added."""
    if family not in FAMILIES:
        raise ValueError("This kind of light is not supported")
    module = FAMILIES[family]
    if hasattr(module, "pair"):
        added = {entry["id"] for entry in store.lights()}
        return {"choose": [{**_shown(entry), "added": entry["id"] in added} for entry in _bridge(family, address, port, **layout)], **lights()}
    if hasattr(module, "nearby"):
        entry, = module.lights(address)
    else:
        port = port or module.PORT
        entry, = module.lights(net.local(address), port and int(net.number(port, 1, 65535)), **layout)
    old = next((e for e in store.lights() if e["id"] == entry["id"]), None)
    if old:  # added again, for example after a change of its LEDs: what the user entered stays
        entry.update({key: old[key] for key in ("name", "near", "own", "density", "spacing", "chipset", "order", "guess", *power.ANSWERS) if key in old})
        length = [fact for fact in old.get("facts", ()) if fact[0] == "Length" and fact[2:] == [SAID]]
        if "zone" in entry:
            entry.update({key: old[key] for key in ("length", "zone", "facts")})
        elif length and not any(fact[0] == "Length" for fact in entry.get("facts", ())):
            entry.update(length=old["length"], facts=entry.get("facts", []) + length)
    if setup and light.place(entry).kind == "strip":
        ipc.leave(DRAFT, json.dumps(store.clean(entry)))
        return {**lights(), "setup": _shown(entry)}
    store.put(entry)
    return {**lights(), "added": entry["id"]}


def setup(id, new=False, **said):
    """All that its user says about a strip, at once: a `new` one is added with it. See _described() for `said`."""
    entry = _described(_draft(id) if new else _entry(id), **said)
    store.put(entry)
    if new:
        ipc.receive(DRAFT)
    return {**lights(), "added": entry["id"]}


def _described(entry, length=None, density=None, spacing=None, chipset=None, order=None, volts=None, amps=None, watts=None, plug=None, sure=None, guess=None):
    """The entry of a strip with these answers and no others. `guess`: what its user says not to know, of power.GUESSED: `spacing` is only taken for it then, and `volts` may be missing. None: its user does not know it, which its length can't be, nor what its colors and its supply
    depend on. The values are those of adjust() and feed(), a chip of power.CHIPS and one of ORDERS. All stays on this computer: none is sent to the light."""
    asks, said = _asks(entry), {key: value for key, value in (("volts", volts), ("amps", amps), ("watts", watts), ("plug", plug), ("sure", sure)) if value is not None}
    if light.place(entry).kind != "strip":
        raise ValueError("Only a strip has to be set up")
    if length is None:
        raise ValueError("Enter how long the strip is")
    if spacing is None and {"leds", "chipset"} <= {*asks}:
        raise ValueError("Enter how many LEDs it has and how many one chip lights")
    for value, known in (chipset, tuple(power.CHIPS)), (order, ORDERS):
        if value is not None and value not in known:
            raise ValueError(f"Choose one of {', '.join(known)}")
    entry = {key: value for key, value in entry.items() if key not in ("density", "spacing", "chipset", "order", "guess")}
    entry.update({key: value for key, value in (("chipset", chipset), ("order", order)) if value not in (None, ORDERS[0])})
    if unsure := power.guesses({"guess": guess}):
        entry["guess"] = list(unsure)
    _size(entry, length, density, spacing)
    lights = max(length / spacing if spacing else 0, 0 if "leds" in asks and volts != 5 else length * density / 1000 if density else 0, 0 if "zone" in entry else entry["count"])
    if power.likely(length, lights):
        raise ValueError(f"{round(lights)} lights can't be on {length / 1000:g} m. Look at both numbers again")
    if asks or said:
        entry = _fed(entry, said)
        if volts is None and "volts" not in unsure:
            raise ValueError("Enter the volts of the supply")
    return entry


def cancel():
    """Forget the strip that nobody has set up."""
    ipc.receive(DRAFT)
    return lights()


def rename(id, name):
    entry = _entry(id)
    entry["name"] = net.text(name, default=entry["name"])
    store.put(entry)
    return lights()


def adjust(id, length=None, density=None, spacing=None, near=None):
    """What only the user knows about a strip: its length in millimetres (50 to 20000, as on the desk), its LEDs per metre
    (1 to 2000), the millimetres that one chip lights (1 to 1000), and "near", see above. None leaves a value as it is.
    All stays on this computer: none of it is sent to the light. A length set on the desk goes before this one."""
    entry = _entry(id)
    if light.place(entry).kind != "strip" and (length, density, spacing) != (None,) * 3:
        raise ValueError("Only a strip has a length")
    _size(entry, length, density, spacing)
    if near is not None:
        if type(near) is not bool:
            raise ValueError("Choose on or off")
        entry["near"] = near
    store.put(entry)
    return lights()


def _chips(length, spacing):
    return min(1000, max(2, round(length / spacing)))


def _size(entry, length, density, spacing):
    """Write these into an entry, each unless it is None. ValueError with what is allowed."""
    for key, value, (low, high), name in (("length", length, desk.LENGTHS, "a length from 50 to 20000 mm"),
                                          ("density", density, (1, 2000), "1 to 2000 LEDs per metre"),
                                          ("spacing", spacing, (1, 1000), "1 to 1000 mm per chip")):
        if value is not None:
            if net.number(value, low, high, 0) == 0:
                raise ValueError("Enter " + name)
            entry[key] = value if key == "spacing" else round(value)
    if entry.get("spacing", 0) > entry["length"]:
        raise ValueError("One chip can't light more than the whole strip")
    if length is not None:
        entry["facts"] = [fact for fact in entry.get("facts", ()) if fact[0] != "Length"] + [["Length", f"{entry['length'] / 1000:.2f} m", SAID]]
    if "zone" in entry and "spacing" in entry:  # where its one color is taken from: the middle of every chip
        entry["zone"] = _chips(entry["length"], entry["spacing"])


def feed(id, volts=None, amps=None, watts=None, plug=None, sure=None):
    """What feeds a strip, see power.py: all answers at once, and None for one that the user does not know."""
    entry, said = _entry(id), {key: value for key, value in (("volts", volts), ("amps", amps), ("watts", watts), ("plug", plug), ("sure", sure)) if value is not None}
    store.put(_fed(entry, said))
    return lights()


def _fed(entry, said):
    """The entry with exactly these answers about what feeds it. ValueError if one can't be."""
    if light.feeds(entry, FAMILIES[entry["family"]].Light.feed) != "user":
        raise ValueError("Its maker has seen to its power supply")
    if power.checked(said) != said:
        raise ValueError("Enter 5, 12 or 24 V, 0.1 to 100 A and 0.5 to 100 W per metre")
    if wrong := power.clash(entry.get("chipset"), said.get("volts")):
        raise ValueError(wrong)
    return {**{key: value for key, value in entry.items() if key not in power.ANSWERS}, **said}


def play(id, effect=None, speed=5, brightness=255):
    """Let the light run an effect of its own, by its number in "effects" of its family from 1, or None for ours again."""
    entry = _entry(id)
    if effect is None:
        entry.pop("own", None)
    elif not 0 < net.number(effect, 0, 1000) <= len(getattr(FAMILIES[entry["family"]], "EFFECTS", ())):
        raise ValueError("The light does not have this effect")
    else:
        entry["own"] = {"effect": effect, "speed": int(net.number(speed, 1, 10)), "brightness": int(net.number(brightness, 0, 255))}
    store.put(entry)
    return lights()


def test(id, order=None, last=False, **said):
    """Show red, green, blue, then white with a red first quarter: the user sees which light it is and where it begins. `order` tries that order
    of colors instead of the saved one, and `last` lights only the last LED. Also for a strip on a serial port, if the service lights it, and for one that is being set up: `said` is then
    all that setup() would get, as nothing is lit before it is known what feeds it."""
    if order is not None and order not in ORDERS:
        raise ValueError(f"Choose one of {', '.join(ORDERS)}")
    serial = isinstance(id, str) and id.startswith("serial:")
    entry = None if serial else next((entry for entry in store.lights() if entry["id"] == id), None) or _described(_draft(id), **said)
    request = light.request(id)
    if order or last is True:
        ipc.leave(request + "-what", light.LAST if last is True else order)
    ipc.send(request)
    time.sleep(.6)
    if not ipc.receive(request):  # the service took it, so it is lit and shows it between its own frames
        return {**lights(), "tested": {"by": "service"}}
    tried = light.trial(request)
    if serial:
        raise ValueError("This strip is not lit now")
    lamp = make(entry)
    lamp.tested, lamp.trial, blank = time.monotonic(), tried, bytes(lamp.device.rows * lamp.device.columns * 3)
    try:
        while lamp.tested is not None:
            lamp.draw(lamp.sent or blank)  # after the last color nothing more: a light that can't get back its own keeps that one
            if not lamp.online:
                raise ValueError(lamp.state)
            time.sleep(1 / lamp.fps)
        return {**lights(), "tested": {"by": "helper", "state": lamp.state, "delay_ms": round(1000 * lamp.lead)}}
    finally:
        lamp.release()


def _drop(entries, doors=()):
    """Forget lights, and end the key that only they needed where the family can. "problem" tells if that did not work."""
    keys = {door: store.key(door) for door in {*doors, *(entry.get("door") for entry in entries)} if door and store.key(door)}
    for entry in entries:
        store.remove(entry["id"])
    for door in doors:
        store.set_key(door, None)
    problems = []
    for door, key in keys.items():
        family = door.partition(":")[0]
        if store.key(door) or not hasattr(FAMILIES.get(family), "unpair"):
            continue
        end = time.monotonic() + PATIENCE
        while time.monotonic() < end and any(make(entry, key).recall() is not None for entry in entries if entry.get("door") == door):
            time.sleep(.1)  # the service needs the key to give the light back first
        problems.append(FAMILIES[family].unpair(key["address"], key["port"], key))
    return {**lights(), **({"problem": "; ".join(filter(None, problems))} if any(problems) else {})}


def remove(id):
    """Forget a light, and the key of its bridge if it was the last one there. It returns to normal as soon as the service lets go.
    "problem" says if its key stays valid in the light, because that could not be reached. "removed" is what restore() takes, None if its key has ended."""
    at, entry = next(((at, entry) for at, entry in enumerate(store.lights()) if entry["id"] == id), (0, None))
    told = _drop([entry] if entry else [])
    return {**told, "removed": {"entry": entry, "at": at} if entry and (not entry.get("door") or store.key(entry["door"])) else None}


def restore(entry, at):
    """Add a light again as it was before remove(), with all that its user said about it, and in its place: the names of equal ones follow the order."""
    entry = store.clean(entry)
    if entry["family"] not in FAMILIES or entry.get("door") and not store.key(entry["door"]):
        raise ValueError("Its key has ended. Add it once more")
    store.put(entry, int(net.number(at, 0, 10000)))
    return lights()


def forget(family, address):
    """Forget a bridge, its key and all its lights."""
    doors = [door for door, (place, _) in store.doors().items() if door.startswith(f"{family}:") and place == address]
    return _drop([entry for entry in store.lights() if entry.get("door") in doors], doors)
