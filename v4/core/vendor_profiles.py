"""Read lighting profiles from vendor exports and the local SteelSeries databases."""
import copy
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from . import looks, settings
from .layout import X11_KEYS
from .legacy_lighting import CATEGORY as EARLIER, GG, LAPTOP, TITLES, backward, palette, steel_layers
from .scene import BLACKWIDOW_V4, GOLIATHUS

# Profiles are named and sorted by what they show and which lights they are for, not by whose program they came from.
DESK = "Whole desk"
FLOWS = "Flows"
PAIR = "Keyboard and mousepad"
MOUSE = "Mouse"
VENDORS = (DESK, LAPTOP, FLOWS, PAIR, MOUSE, EARLIER)  # the groups of imported profiles
AURORA = "Aurora Desk"
FLOW_TITLES = {"Aqua": "Aqua Flow", "Default": "Pastel Flow", "Drain": "Drain Flow", "Freeway": "Freeway Flow"}
ASSETS = settings.FOLDER / "v4" / "assets"
GG_INSTALL = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "SteelSeries" / "GG" / "apps" / "engine"

# Brightness and color stay editable. These effects use the existing M99 lighting-only transport.
MOUSE_EFFECTS = (
    ("Off", "off", "sync"), ("Solid", "steady", "sync"), ("Breathing", "ripple", "breathe"),
    ("Cyclic trail", "lightning", "helix"), ("Neon", "neon", "sync"), ("Wave", "wave", "wave"),
    ("Click reaction", "reaction", "ripple"), ("Trail", "trail", "comets"), ("Slide", "drag", "scanner"),
    ("Yo-yo", "yo-yo", "scanner"),
    ("Marbles", "marbles", "fireflies"), ("Meteor", "stars", "stars"),
)
EXTENDED = {
    28: (4, 21), 29: (5, 14), 53: (1, 19), 55: (0, 15), 56: (5, 11),
    71: (1, 16), 72: (4, 16), 73: (1, 17), 75: (5, 15), 77: (5, 17),
    79: (2, 16), 80: (5, 16), 81: (2, 17), 82: (1, 15), 83: (2, 15),
    91: (5, 2), 93: (5, 13),
}


def _query(path, statement):
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        return db.execute(statement).fetchall()


def _rgb(value):
    return value["red"] << 16 | value["green"] << 8 | value["blue"]


def _gg_rgb(value):
    return value["r"] << 16 | value["g"] << 8 | value["b"]


def _titan_part(data, keyboard):
    effects, lights = {}, {}
    for key, entry in data.items():
        if not key.startswith("effect_") or not isinstance(entry, dict) or not entry.get("num_colors"):
            continue
        stops = [[pos["pos"], _gg_rgb(color)] for pos, color in zip(entry["positions"], entry["colors"])][:entry["num_colors"]]
        if stops:
            effects[key[7:]] = {
                "stops": sorted(stops), "seconds": max(.1, entry["speed"] / 100), "scale": entry["scale"],
                "axis": entry["direction_type"], "inward": bool(entry["direction_inverted"]),
                "moving": bool(entry["has_direction"]), "x": entry["focal_x"], "y": entry["focal_y"],
            }

    for key, block in data.items():
        if key.startswith("key_illumination" if keyboard else "zone_illumination") and isinstance(block, dict):
            elements = block.get("elements") or next(iter(block.get("layout_variants", ())), {}).get("elements", [])
            for element in elements:
                info = element["info"]
                slot = str(element["hid" if keyboard else "zone"])
                effect = info["effect_index"]
                lights[slot] = [_gg_rgb(info["init"])] if info["settings_mask"] & 1 or str(effect) not in effects else effect
    return {"effects": effects, "lights": lights}


def steel_profiles(database):
    """The GT77-specific deployed Engine profiles, read with SQLite's WAL-consistent snapshots."""
    parts = {269: "rear", 292: "keyboard"}
    found = {}
    rows = _query(database, """SELECT device_id, name, settings FROM configurations
                              WHERE device_id IN (269, 292) AND is_deleted IS NOT 1
                              ORDER BY active, last_deployed""")
    for device, name, raw in rows:
        part = _titan_part(json.loads(raw), device == 292)
        if part["lights"]:
            found.setdefault(name, {})[parts[device]] = part
    return found


def aurora_layers(source):
    native = steel_layers(source)
    master = next((layer for layer in native if layer["lights"][0]["device"] == "1038:1146"
                   and len(layer["colors"]) > 1), None)
    if master is None:
        master = next(layer for layer in native if len(layer["colors"]) > 1)
    common = {key: copy.deepcopy(value) for key, value in master.items() if key != "lights"}
    if common.pop("spread", None):  # rings on the device itself; across the desk the same colors roll as a wave
        if common.pop("reverse", 0):
            common["colors"] = backward(common["colors"])
        common.pop("origin_x", None)
        common.pop("origin_y", None)
        common.update(pattern="wave", direction=180., mirror=1.)
    common.update(label="Aurora across the desk", mouse_effect="wave")
    rear = source.get("rear", {}).get("effects", {}).get("0")
    if rear and len(rear["stops"]) <= 8:
        common["mouse_colors"] = [color for _, color in rear["stops"]]

    # GG uses a radial rainbow for the keys and a separate, slower wave for
    # the chassis. Give the external keyboard the key effect as well.
    keys = next((layer for layer in native if layer["lights"][0]["device"] == "1038:113a"
                 and len(layer["colors"]) > 1), None)
    if keys:
        native.append({**copy.deepcopy(keys), "label": "Aurora on the desk keyboard",
                       "lights": [{"device": BLACKWIDOW_V4.id}], "spread": 1.})
    return [common, *native]


def _prism_graphics(section):
    return section.get("globalConfig", {}).get("graphics", ())


def prism_profiles(database):
    rows = _query(database, """SELECT name, config_json FROM configs WHERE is_deleted=0
                               AND is_hidden_immutable=0 ORDER BY name""")
    for name, raw in rows:
        profile = json.loads(raw)
        layers = []
        for graph in sorted(_prism_graphics(profile["base"]), key=lambda item: item["zIndex"]):
            if graph["type"] != 0 or not graph.get("hasForeground"):
                continue
            foreground = graph["foreground"]
            stops = [(100 * item["position"] / 256, _rgb(item["color"]))
                     for item in foreground["gradient"]["colors"]]
            wavelength = foreground.get("spatialWavelength", 0)
            layer = {"pattern": "sync", "colors": palette(stops), "seconds": foreground["duration"] / 1000}
            if wavelength:
                if foreground.get("phaseMatrixShape") == 1:
                    layer.update(pattern="radial", reverse=float(wavelength < 0))
                else:
                    layer.update(pattern="wave", direction=180 if wavelength < 0 else 0)
                layer["scale"] = max(100, abs(wavelength) * 5)
            layers.append(layer)
        if layers:
            yield {
                "name": FLOW_TITLES.get(name, name), "category": FLOWS, "layers": layers,
                "vendor_note": "Desk adaptation of the global Prism effects. The saved per-device maps target other models.",
                "vendor_key": f"prism:{name}",
            }


def _razer_cell(led):
    row, col = led["row"], led["col"]
    kind = led.get("inputType")
    if not kind and col in (0, 25) and 0 <= row <= 8:
        return 6, row + (9 if col == 25 else 0)
    if not kind:
        return None
    scan, flags = json.loads(led["inputData"])
    if kind == "dkm":
        if 32 <= scan <= 37:
            return 37 - scan, 0
        if 82 <= scan <= 85:
            return 0, 103 - scan
        return (5, 12) if scan == 1 else None
    if flags == 2:
        return EXTENDED.get(scan)
    return (0, 17) if flags == 4 and scan == 29 else X11_KEYS.get(scan + 8)


def _razer_masks(devices):
    masks = {}
    for device in devices:
        vid = int(device.get("vendorId", 0x1532))
        pid = int(device["productId"])
        if vid != 0x1532 or pid not in (0x0287, 0x0C02) or not device.get("leds"):
            continue
        if pid == 0x0C02:
            masks.setdefault(GOLIATHUS.id, set()).add((0, 0))
        else:
            cells = masks.setdefault(BLACKWIDOW_V4.id, set())
            cells.update(cell for led in device["leds"] if (cell := _razer_cell(led)) is not None)
    return masks


def _razer_groups(raw):
    regions = [(region["params"], _razer_masks(region["devices"])) for region in raw
               if region.get("devices")]
    return [(params, masks) for params, masks in regions if any(masks.values())]


def _razer_layer(kind, params, masks):
    stops = [(item["Stop"], item["Color"]) for item in params.get("colorStops", [])]
    if not stops and type(params.get("color")) is int:
        stops = [(0, params["color"])]
    if not stops:
        raise ValueError(f"{kind} has no supported color stops")
    layer = {"pattern": kind, "colors": palette(stops),
             "seconds": max(.5, params.get("duration", 6000) / 1000),
             "lights": [{"device": device, "cells": [list(cell) for cell in sorted(cells)]}
                        for device, cells in sorted(masks.items()) if cells]}
    if kind == "wave":
        width, speed = params.get("width", 350), params.get("speed", 50)
        layer.update(scale=max(100, width), seconds=max(1., min(60., width / max(1, speed))),
                     direction=params.get("angle", 0), mirror=float(bool(params.get("split"))))
    return layer


def razer_profiles(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    verbs = {"spectrum": "sync", "static": "sync", "wave": "wave", "breathing": "breathe"}
    found, skipped = [], []
    for profile in raw["profiles"]:
        title = profile["title"]
        try:
            layers = []
            for source in profile["layers"]:
                if not source.get("visible", True):
                    continue
                kind = verbs[source["name"]]
                groups = _razer_groups(source["regions"])
                # Keep the mousepad's own color phase. Adjacent keyboard phases
                # share a layer when a saved Chroma wave exceeds Studio's limit.
                if len(groups) > looks.LAYERS:
                    keyboard = []
                    standalone = []
                    for params, masks in groups:
                        if frozenset(masks) == {BLACKWIDOW_V4.id}:
                            keyboard.append((params, masks))
                        else:
                            standalone.append((params, masks))
                    for i in range(0, len(keyboard), 2):
                        chunk = keyboard[i:i+2]
                        merged = set().union(*(masks[BLACKWIDOW_V4.id] for _, masks in chunk))
                        standalone.append((chunk[0][0], {BLACKWIDOW_V4.id: merged}))
                    groups = standalone
                layers.extend(_razer_layer(kind, params, masks) for params, masks in groups)
            if not layers or len(layers) > looks.LAYERS:
                raise ValueError("unsupported layer count")
        except (KeyError, ValueError, TypeError) as error:
            skipped.append(f"{title} ({error})")
            continue
        covered = {entry["device"] for layer in layers for entry in layer["lights"]}
        on = " and ".join(word for device, word in ((BLACKWIDOW_V4.id, "keyboard"), (GOLIATHUS.id, "pad")) if device in covered)
        short = re.sub(r"^\d+\s*-\s*", "", title)[:settings.NAME_LENGTH - len(on) - 3].rstrip()  # without a list number
        found.append({"name": f"{short} ({on})", "category": PAIR, "layers": layers,
                      "vendor_note": "Imported from a Chroma Studio export. Wave speed and grouped phases are approximated.",
                      "vendor_key": f"chroma:{profile['id']}"})
    return found, skipped


def mouse_profiles():
    for label, effect, pattern in MOUSE_EFFECTS:
        colors = [0] if effect == "off" else [0x0300C9, 0xFF00FF, 0x00FFFF, 0x00C43E]
        background = {"pattern": "sync" if pattern == "ripple" else pattern, "colors": colors, "mouse_effect": effect}
        layers = [background]
        if pattern == "ripple":
            layers.append({"pattern": "ripple", "colors": colors, "blend": "add"})
        yield {"name": f"Mouse {label}", "category": MOUSE, "layers": layers,
               "vendor_note": "Uses the mouse's built-in effect. Other lights use Studio's rendering.",
               "vendor_key": f"m99:{effect}"}


def unchanged(look):
    """Whether a profile is still as it was imported. Ones without an import on record count as unchanged until painted."""
    if any("paint" in layer for layer in look["layers"]):
        return False
    return "vendor_baseline" not in look or look["vendor_baseline"] == _fingerprint(look["layers"])


def _fingerprint(layers):
    data = json.dumps(looks.numbered(layers), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()


def refresh(store, candidates):
    """Update imports only while their rendered layers match the last import."""
    added, updated, kept = [], [], []
    with store.edit("Update vendor lighting profiles") as data:
        known = {look.get("vendor_key"): look for look in data["looks"] if look.get("vendor_key")}
        legacy = {look.get("legacy_source"): look for look in data["looks"] if look.get("legacy_source")}
        for source in candidates:
            entry = {**source}
            name = entry.pop("name")
            before = entry.pop("legacy_source", None)  # its name in an import from before it had a vendor_key
            entry["layers"] = looks.numbered(entry["layers"])
            key = entry["vendor_key"]
            checksum = _fingerprint(entry["layers"])
            found = known.get(key)
            if found:
                if found["vendor_baseline"] != _fingerprint(found["layers"]):
                    kept.append(found["name"])
                    continue
                if found["vendor_baseline"] != checksum:
                    tempo = found.get("default", found)["tempo"]
                    found.update(entry, vendor_baseline=checksum, default={"layers": entry["layers"], "tempo": tempo})  # a reset goes to the new import
                    updated.append(found["name"])
                continue
            if before in legacy:
                found = legacy[before]
                found.update(vendor_key=key, vendor_note=entry["vendor_note"], vendor_baseline=checksum)
                continue
            used = looks.add(data, name, entry["layers"], entry["category"], entry.get("original", ""))
            found = looks.find(data, used)
            found.update(entry, vendor_baseline=checksum)
            known[key] = found
            added.append(used)
    return added, updated, kept


def import_chroma(store, path):
    candidates, skipped = razer_profiles(path)
    return refresh(store, candidates), skipped


def import_local(store):
    notes, candidates = [], []
    engine = GG_INSTALL / "db" / "database.db"
    try:
        steel = steel_profiles(engine) if engine.is_file() else {}
    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        notes.append(f"SteelSeries Engine: {error}")
        steel = {}
    if not steel:
        bundled = ASSETS / "steelseries_profiles.json"
        if bundled.is_file():
            steel = json.loads(bundled.read_text(encoding="utf-8-sig"))
    for name, profile in steel.items():
        try:
            candidates.append({"name": TITLES.get(name, name)[:settings.NAME_LENGTH], "category": LAPTOP,
                               "layers": steel_layers(profile), "legacy_source": f"{GG}: {name}",
                               "original": "steel" if name == "Aurora" else "",
                               "vendor_note": "Titan keyboard and rear lighting. Wave geometry uses the Studio desk model.",
                               "vendor_key": f"engine:{name}"})
        except (KeyError, TypeError, ValueError) as error:
            notes.append(f"{GG} {name}: {error}")
    if "Aurora" in steel:
        candidates.append({"name": AURORA, "category": DESK, "layers": aurora_layers(steel["Aurora"]), "whole_desk": True,
                           "original": "msi-aurora", "vendor_key": "engine:msi-aurora",
                           "vendor_note": "Uses Aurora on the whole desk while holding per-device look overrides in reserve."})
    prism = GG_INSTALL / "prism" / "db" / "database.db"
    if prism.is_file():
        try:
            candidates.extend(prism_profiles(prism))
        except (OSError, sqlite3.Error, ValueError, KeyError) as error:
            notes.append(f"SteelSeries Prism: {error}")
    export = settings.FOLDER / "Razer Lighting - Four Styles.ChromaEffects"
    if export.is_file():
        try:
            profiles, skipped = razer_profiles(export)
            candidates.extend(profiles)
            notes.extend(skipped)
        except (OSError, ValueError, KeyError, TypeError) as error:
            notes.append(f"Razer Chroma: {error}")
    candidates.extend(mouse_profiles())
    return refresh(store, candidates), notes
