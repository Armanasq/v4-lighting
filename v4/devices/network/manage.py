"""What a window needs to find, add, name, test and remove lights: plain functions with plain data in and out.

Every function returns a new dict with "lights" (all that are added), "network" (where search() looks) and
"families", plus what it did: "found", "added" or "tested". A problem is a ValueError with a text for the user, or an
OSError if the light can't be reached. They take up to a few seconds, so never call them on the thread of a window;
__main__.py offers them as a process. The service notices each change by itself.

A light: id, family, kind ("strip" can be laid out in core/desk.py, "other" can't), name, address, count, rows,
length (millimetres) and facts, [[name, value, source], ...]: only what the light told, or how it was assumed.
"""
import time

from ...core import ipc
from . import FAMILIES, discovery, light, make, net, store


def _shown(entry):
    module, strip = FAMILIES[entry["family"]], light.place(entry).kind == "strip"
    facts = [[name, value, module.SOURCE] for name, value in entry.get("facts", ())]
    if strip:
        facts.append(["Length", f"{entry['length'] / 1000:.2f} m", "assumed, for 60 LEDs per metre, until you set it on the desk"])
    return {**{key: entry[key] for key in ("id", "family", "name", "address", "count", "length")},
            "rows": entry.get("rows", 1), "kind": "strip" if strip else "other", "facts": facts}


def _entry(number):
    for entry in store.lights():
        if entry["id"] == number:
            return entry
    raise ValueError("This light has been removed")


def lights():
    return {"lights": [_shown(entry) for entry in store.lights() if entry["family"] in FAMILIES],
            "network": ", ".join(str(network) for *_, network in discovery.networks()),
            "families": {family: {"name": module.NAME, "hint": module.HINT} for family, module in FAMILIES.items()}}


def search():
    """Ask the local network once, for three seconds. "found": family, kind, name, address, port and added."""
    result = []
    for item in discovery.search(FAMILIES):
        family, address, port = item["family"], item["address"], item["port"]
        number = item["serial"] and store.ident(family, item["serial"])
        known = next((entry for entry in store.lights() if entry["id"] == number), None)
        if known and (known["address"], known["port"]) != (address, port):  # its router gave it a new one
            store.put({**known, "address": address, "port": port})
        result.append({"family": family, "kind": FAMILIES[family].NAME, "name": item["name"] or FAMILIES[family].NAME,
                       "address": address, "port": port, "added": bool(known)})
    return {**lights(), "found": sorted(result, key=lambda item: (item["name"].lower(), item["address"]))}


def add(family, address, port=None):
    """Talk to a light for the first time: one from search(), or any address of the local network."""
    if family not in FAMILIES:
        raise ValueError("This kind of light is not supported")
    module = FAMILIES[family]
    entry, = module.lights(net.local(address), int(net.number(port or module.PORT, 1, 65535)))
    old = next((e for e in store.lights() if e["id"] == entry["id"]), None)
    if old:  # added again, for example after a change of its LEDs: the user's name stays
        entry["name"] = old["name"]
    store.put(entry)
    return {**lights(), "added": entry["id"]}


def rename(id, name):
    entry = _entry(id)
    entry["name"] = net.text(name, default=entry["name"])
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
            lamp.draw(blank)
            if not lamp.online:
                raise ValueError(lamp.state)
            time.sleep(1 / lamp.fps)
        return {**lights(), "tested": {"by": "helper", "state": lamp.state, "delay_ms": round(1000 * lamp.lead)}}
    finally:
        lamp.release()


def remove(id):
    """Forget a light and its key. It returns to normal as soon as the service lets go."""
    store.remove(id)
    return lights()
