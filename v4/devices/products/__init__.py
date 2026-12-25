"""The product list: which lights exist, and which driver is right for each. README.md says how to add one.

    families/<how it talks>.json   one per protocol, with its driver, its dangers and where the knowledge comes from
    makers/<maker>.json            the products of a maker, each with its family and what tells it from others
    shared.json                    USB numbers that must get nothing: mostly those of many products, where the commands of one can break another
    others.json                    what OpenRGB and OpenRazer list; written by tests/support/make_catalog.py

    python3 -m v4.devices.products     # says what is wrong in families/ and makers/, or that nothing is

It is data: a driver still accepts only what its own code allows, so a wrong line here can't make it send anything new.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent
KINDS = ("keyboard", "keypad", "mouse", "mousepad", "headset", "headset stand", "microphone", "speaker", "gamepad", "strip", "light",
         "monitor", "laptop", "motherboard", "gpu", "cooler", "fan", "case", "accessory", "receiver")
PROOFS = {"tested": "", "written": "never tried on a real one"}  # and what the user should know about it
BUSES, SYSTEMS = ("usb", "bluetooth", "network", "serial", "program"), ("linux", "win32")
CONTROLS = "each light", "zones", "one color", "effects"
# What feeds the lights: the maker's own supply that fits them, one that the user chose, or a plug of the device on which the user's strips hang.
POWERS = "maker", "user", "port"
# What an entry can ask for in "when", and how that is written.
WHEN = {"board": r".+", "release": r"[0-9a-f]{4}", "product": r".+", "usage": r"[0-9a-f]{4}:[0-9a-f]{4}", "descriptor": r"[0-9a-f]{16}"}
FAMILY = {"name": str, "driver": str, "bus": str, "systems": list, "control": str, "keeps": (bool, str), "power": str, "danger": str, "sources": list, "note": str}
FAMILY_MORE = {"needs": list, "function": str, "brands": list, "license": str, "native": str, "shape": list, "fps": int, "match": dict, "warn": str, "outputs": list, "amps": (dict, type(None)), "after": str}
# How a family recognizes a device of any maker by itself: the usage that an interface declares, and if needed its maker and a part of its serial text.
MATCH = {"usage": WHEN["usage"], "vendor": r"[0-9a-f]{4}", "serial": r".+"}
PRODUCT = {"id": str, "name": str, "kind": str, "family": str, "proof": str}
PRODUCT_MORE = {"when": dict, "model": str, "lights": str, "sources": list, "interface": int, "shape": list, "protocol": dict, "openrgb": list, "outputs": list, "amps": (dict, type(None))}


def _read(folder):
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted((HERE / folder).glob("*.json"))}


def _shared():
    return json.loads((HERE / "shared.json").read_text(encoding="utf-8"))["numbers"]


@lru_cache(maxsize=None)
def families():
    """{family: what its file says}."""
    return _read("families")


def matching():
    """[(family, what it recognizes a device by), ...], the most particular first."""
    found = [(name, family["match"]) for name, family in families().items() if "match" in family]
    return sorted(found, key=lambda item: ("serial" in item[1], "vendor" in item[1]), reverse=True)


@lru_cache(maxsize=None)
def products():
    """{vendor:product: [product with its "maker", ...]}. An id can stand for several products."""
    found = {}
    for file in _read("makers").values():
        for product in file["products"]:
            found.setdefault(product["id"], []).append({"maker": file["maker"], **product})
    return found


@lru_cache(maxsize=None)
def others():
    """{id: [(name, maker, kind, {project: how it is reached}), ...]}."""
    found = {}
    for number, *entry in json.loads((HERE / "others.json").read_text(encoding="utf-8"))["devices"]:
        found.setdefault(number, []).append(tuple(entry))
    return found


@lru_cache(maxsize=None)
def dangers():
    """{id: why nothing may be sent to it}."""
    return {number: entry["danger"] for entry in _shared() for number in entry["ids"]}


@lru_cache(maxsize=None)
def left_alone(key="openrgb"):
    """{what OpenRGB calls whatever has one of these numbers: why nothing may be sent to it}. No other device has such a name there. With
    "openrgb_before" what 0.7 called them, which today can be the name of another device."""
    return {name: entry["danger"] for entry in _shared() for name in entry.get(key, ())}


def fits(product, facts):
    """Whether a device has everything that the entry asks for. What is not known about the device does not fit. A fact
    can be several values, as a device has several usages."""
    return all(value in (fact if isinstance(fact, (tuple, list)) else (fact,))
               for name, value in product.get("when", {}).items() for fact in (facts.get(name),))


def _amps(entry):
    """Whether "amps" says what a plug may give, and who says so."""
    amps = entry.get("amps")
    return amps is None or (amps.keys() == {"each", "all", "source"} and str(amps["source"]).startswith("https://")
                            and all(type(v) in (int, float) and 0 < v <= 50 for v in (amps["each"], amps["each"] if amps["all"] is None else amps["all"])))


def problems(families, makers, shared=()):
    """What is wrong in the lists, in words for whoever wrote the line."""
    def keys(where, entry, must, may):
        for name in must.keys() - entry.keys():
            yield f"{where}: \"{name}\" is missing"
        for name, value in entry.items():
            wanted = must.get(name) or may.get(name)
            if not wanted:
                yield f"{where}: \"{name}\" is not known here"
            elif not isinstance(value, wanted):
                yield f"{where}: \"{name}\" must be a {' or '.join(one.__name__ for one in (wanted if isinstance(wanted, tuple) else (wanted,)))}"

    for name, family in families.items():
        where = f"families/{name}.json"
        wrong = [*keys(where, family, FAMILY, FAMILY_MORE)]
        yield from wrong
        if wrong:
            continue
        if not re.fullmatch(r"(backends|network)\.\w+", family["driver"]) or not (HERE.parent / (family["driver"].replace(".", "/") + ".py")).exists():
            yield f"{where}: there is no driver {family['driver']}"
        if family["driver"] == "backends.hid" and not (family.get("fps", 0) > 0 and (HERE.parents[1] / f"native/{family.get('native')}.c").exists()):
            yield f"{where}: a family of backends.hid needs \"native\", the name of its C file, and \"fps\""
        for key, allowed in ("bus", BUSES), ("control", CONTROLS), ("power", POWERS):
            if family[key] not in allowed:
                yield f"{where}: \"{key}\" must be one of {', '.join(allowed)}"
        if family["keeps"] not in (True, False, "unknown"):
            yield f"{where}: \"keeps\" must be true, false or \"unknown\""
        if not family["systems"] or set(family["systems"]) - set(SYSTEMS):
            yield f"{where}: \"systems\" must name some of {', '.join(SYSTEMS)}"
        if not family["sources"]:
            yield f"{where}: \"sources\" must say where the protocol is documented"
        its = [p for file in makers.values() for p in file.get("products", ()) if isinstance(p, dict) and p.get("family") == name]
        if (family["power"] == "port") != ("amps" in family) or family["power"] != "port" and any("outputs" in one or "amps" in one for one in (family, *its)):
            yield f"{where}: with \"outputs\", \"power\" is \"port\", and \"amps\" says what one and all may give and who says so, or null"
        for one in (family, *its):
            if not _amps(one):
                yield f"{where}: \"amps\" of {one.get('name')} must be null or have \"each\", \"all\" (or null) in amperes and \"source\", an address"
        match = family.get("match", {"usage": "0000:0000"})
        if "usage" not in match or any(key not in MATCH or not re.fullmatch(MATCH[key], str(value)) for key, value in match.items()):
            yield f"{where}: \"match\" needs a \"usage\" like ff60:0061, and can have {' and '.join(key for key in MATCH if key != 'usage')}"
        if set(family.get("needs", ())) - WHEN.keys():
            yield f"{where}: \"needs\" can only name {', '.join(WHEN)}"
    seen = {}
    for name, file in makers.items():
        where = f"makers/{name}.json"
        wrong = [*keys(where, file, {"maker": str, "products": list}, {})]
        yield from wrong
        for product in () if wrong else file["products"]:
            here = f"{where}, {product.get('name') or product.get('id')}"
            wrong = [*keys(here, product, PRODUCT, PRODUCT_MORE)]
            yield from wrong
            if wrong:
                continue
            family, when = families.get(product["family"]), product.get("when", {})
            if not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}", product["id"]):
                yield f"{here}: \"id\" must look like 1532:0287, in small letters"
            if product["kind"] not in KINDS:
                yield f"{here}: \"kind\" must be one of {', '.join(KINDS)}"
            if product["proof"] not in PROOFS:
                yield f"{here}: \"proof\" must be one of {', '.join(PROOFS)}"
            for key, value in when.items():
                if key not in WHEN or not isinstance(value, str) or not re.fullmatch(WHEN[key], value):
                    yield f"{here}: \"when\" can't have \"{key}\": {value!r}"
            if not family:
                yield f"{here}: there is no families/{product['family']}.json"
            if family and family["driver"] == "backends.hid" and "interface" not in product:
                yield f"{here}: \"interface\" must say which USB interface has the lights"
            if product["proof"] == "written" and not product.get("openrgb") and any(key.startswith("openrgb") for entry in others().get(product["id"], ()) for key in entry[3]):
                yield f"{here}: OpenRGB lights it too, so \"openrgb\" must list the names of OpenRGB's detectors for it"
            # A detector for all of a maker takes the device as soon as its own is off (DetectionManager.cpp there, RunHIDDetector).
            elif product["proof"] == "written" and (every := {name for name, *_ in others().get(product["id"][:5] + "*", ())} - {*product.get("openrgb", ())}):
                yield f"{here}: \"openrgb\" must also have {', '.join(every)}, OpenRGB's detector for everything of this maker"
            for key in family.get("needs", ()) if family else ():
                if key not in when:
                    yield f"{here}: its family needs \"{key}\" in \"when\", because its USB number is not enough"
            # Two entries for one number must exclude each other: both ask for the same fact, with different values.
            for other, theirs in seen.get(product["id"], ()):
                if not any(when[key] != theirs[key] for key in when.keys() & theirs.keys() if key != "usage"):
                    yield f"{here}: can't be told from {other}. Both need the same thing in \"when\", with different values"
            seen.setdefault(product["id"], []).append((here, when))
    rows = [line.split() for line in (HERE.parents[1] / "system/openrgb-devices.txt").read_text(encoding="utf-8").splitlines() if line[:1] != "#"]
    opened, named = {f"{vendor}:{number}" for vendor, *numbers in rows for number in numbers}, set()
    for entry in shared:
        where = f"shared.json, {entry.get('ids')}"
        wrong = [*keys(where, entry, {"ids": list, "danger": str, "sources": list}, {"openrgb": list, "openrgb_before": list})]
        yield from wrong
        if wrong:
            continue
        if not entry["danger"] or not entry["sources"]:
            yield f"{where}: \"danger\" and \"sources\" must say what can happen and who says so"
        for number in entry["ids"]:
            if not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}", number):
                yield f"{where}: {number} must look like 1532:0287, in small letters"
            if number in named:
                yield f"{where}: {number} is here twice"
            if number in seen:
                yield f"{where}: {number} is also in makers/, but nothing may be sent to it"
            if number in opened:
                yield f"{where}: {number} is in system/openrgb-devices.txt, which lets OpenRGB open it"
            missing = {name for name, *_, by in others().get(number, ()) if any(key.startswith("openrgb") for key in by)} - {*entry.get("openrgb", ())}
            if missing:
                yield f"{where}: \"openrgb\" must also have {', '.join(sorted(missing))}, the names of OpenRGB's detectors for {number}"
            named.add(number)


def main():
    found = [*problems(_read("families"), _read("makers"), _shared())]
    print("\n".join(found) or f"{sum(map(len, products().values()))} products in {len(families())} families: nothing is wrong")
    return bool(found)
