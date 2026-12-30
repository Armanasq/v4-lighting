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
import threading
import time

from ...core import desk, ipc
from .. import power
from . import FAMILIES, discovery, light, make, net, store

PATIENCE = 8    # seconds for which a removed light may still be given back before its key is ended


def _shown(entry):
    module, strip = FAMILIES[entry["family"]], light.place(entry).kind == "strip"
    facts = [[name, value, *(source or [module.SOURCE])] for name, value, *source in entry.get("facts", ())]
    if strip and not any(fact[0] == "Length" for fact in facts):
        facts.append(["Length", f"{entry['length'] / 1000:.2f} m", module.SIZE])
    return {**{key: entry[key] for key in ("id", "family", "name", "count", "length")},
            "address": "Bluetooth" if hasattr(module, "nearby") else entry["address"], "own": entry.get("own"), "proof": module.Light.proof,
            "near": entry.get("near", False) if module.Light.like is not light.NetworkLight.like else None,
            "runs": module.most(entry["zone"]) if entry.get("pieces") else None,
            "supply": power.checked(entry) if light.feeds(entry, module.Light.feed) == "user" else None, "measured": light.measured(entry),
            "density": entry.get("density"), "spacing": entry.get("spacing"),
            "leds": round(entry["length"] * entry["density"] / 1000) if "density" in entry else None,
            "chips": round(entry["length"] / entry["spacing"]) if "spacing" in entry else None,
            "rows": entry.get("rows", 1), "kind": "strip" if strip else "other", "facts": facts}


def _entry(number):
    for entry in store.lights():
        if entry["id"] == number:
            return entry
    raise ValueError("This light has been removed")


def lights():
    return {"bridges": [{"family": door.partition(":")[0], "address": address, "port": port} for door, (address, port) in store.doors().items()],
            "lights": [_shown(entry) for entry in store.lights() if entry["family"] in FAMILIES],
            "network": ", ".join(str(network) for *_, network in discovery.networks()),
            "families": {family: {"name": module.NAME, "hint": module.HINT, "needs": list(module.NEEDS), "proof": module.Light.proof,
                                  "warning": getattr(module, "WARNING", ""), "effects": list(getattr(module, "EFFECTS", ()))}
                         for family, module in FAMILIES.items()}}


def search():
    """Ask the local network and listen on Bluetooth, for three seconds. "found": family, kind, name, address, port and
    added; "problem" if a part of it was not possible."""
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
                       "address": address, "port": port, "added": bool(known)})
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


def add(family, address, port=None, **layout):
    """Talk to a light for the first time: one from search(), or any address of the local network. The address of a
    Bluetooth light is private, so search() gives a name for it that works here."""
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
        entry.update({key: old[key] for key in ("name", "near", "own", "density", "spacing", "volts", "amps", "watts", "plug") if key in old})
        length = [fact for fact in old.get("facts", ()) if fact[0] == "Length" and fact[2:] == ["entered by you"]]
        if "zone" in entry:
            entry.update({key: old[key] for key in ("length", "zone", "facts")})
        elif length and not any(fact[0] == "Length" for fact in entry.get("facts", ())):
            entry.update(length=old["length"], facts=entry.get("facts", []) + length)
    store.put(entry)
    return {**lights(), "added": entry["id"]}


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
        entry["facts"] = [fact for fact in entry.get("facts", ()) if fact[0] != "Length"] + [["Length", f"{entry['length'] / 1000:.2f} m", "entered by you"]]
    if "zone" in entry and "spacing" in entry:  # where its one color is taken from: the middle of every chip
        entry["zone"] = min(1000, max(2, round(entry["length"] / entry["spacing"])))
    if near is not None:
        if type(near) is not bool:
            raise ValueError("Choose on or off")
        entry["near"] = near
    store.put(entry)
    return lights()


def feed(id, volts=None, amps=None, watts=None, plug=None):
    """What feeds a strip, see power.py: all four answers at once, and None for one that the user does not know."""
    entry, said = _entry(id), {key: value for key, value in (("volts", volts), ("amps", amps), ("watts", watts), ("plug", plug)) if value is not None}
    if light.feeds(entry, FAMILIES[entry["family"]].Light.feed) != "user":
        raise ValueError("Its maker has seen to its power supply")
    if power.checked(said) != said:
        raise ValueError("Enter 5, 12 or 24 V, 0.1 to 100 A and 0.5 to 100 W per metre")
    store.put({**{key: value for key, value in entry.items() if key not in ("volts", "amps", "watts", "plug")}, **said})
    return lights()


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


def test(id):
    """Show red, green, blue, then white with a red first quarter: the user sees which light it is and where it begins."""
    entry = _entry(id)
    request = light.request(id)
    ipc.send(request)
    time.sleep(.6)
    if not ipc.receive(request):  # the service took it, so it is lit and shows it between its own frames
        return {**lights(), "tested": {"by": "service"}}
    lamp = make(entry)
    lamp.tested, blank = time.monotonic(), bytes(lamp.device.rows * lamp.device.columns * 3)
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
