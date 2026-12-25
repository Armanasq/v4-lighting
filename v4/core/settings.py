"""Saved settings: one validated profiles.json next to the app, so the folder stays portable."""
import copy
import json
import logging
import os
import shutil
import time
from pathlib import Path

from . import desk

FOLDER = Path(__file__).resolve().parents[2]
CONFIG = FOLDER / "profiles.json"
SELECTION = FOLDER / "style.txt"

# Shortcut number, name, one-line description. The order is the Ctrl+Menu cycle order.
STYLES = {
    "sync": (1, "Synced Rainbow", "The whole keyboard and mousepad move through one palette together."),
    "aurora": (2, "Per-Key Aurora", "Every key drifts through the palette on its own clock."),
    "ember": (3, "Ember", "A slow glow, like a fire settling."),
    "ice": (4, "Ice Blue", "One steady color."),
    "wave": (5, "Traveling Wave", "Colors roll across the desk and pass from the keyboard to the next device."),
    "drop": (6, "Water Drop", "Dark until you type, or click a key in the picture. Each press sends out a ring."),
    "music": (7, "Music Spectrum", "Follows whatever is playing. Bass on the left, treble on the right."),
}
_RAINBOW = [0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF]
DEFAULTS = {
    "sync": {"seconds": 11.0, "colors": _RAINBOW},
    "aurora": {
        "seconds": 7.5, "colors": _RAINBOW, "per_key": True, "fade": False, "hold": False,
        "independent": True, "random_next": True, "randomness": 100, "constant": False, "constant_seed": 0,
        "pad": {"mode": "shared", "seconds": 10.0, "colors": _RAINBOW, "solid": 0x006CB3,
                "key": [3, 7], "shuffle": False},
    },
    "ember": {"seconds": 4.1, "colors": [0x350300, 0xA61B00, 0xFF7505, 0xA61B00]},
    "ice": {"seconds": 6.0, "colors": [0x006CB3]},
    "wave": {"seconds": 5.0, "colors": _RAINBOW, "direction": 0, "size": 700},
    "drop": {"seconds": 1.6, "colors": [0x00DFFF, 0x367AFF, 0x865BFF, 0xA0FFED], "echo": True,
             "water": True, "thickness": 115, "fade_time": 4.0, "edges": 0},
    "music": {"seconds": 1.0, "colors": [0x00C5FF, 0x36FF99, 0xFFDC42, 0xFF4267], "gain": 0, "release": .14},
    "app": {"brightness": 100, "idle_minutes": 0},
}

# Each device by its id: whether effects reach it in order of its place on the desk ("flow"), at the same moment as
# the keyboard ("mirror"), or not at all because it has a style of its own ("own"); and how bright it is.
DEVICE = {"mode": "flow", "style": "sync", "brightness": 100}
WAYS = ("flow", "mirror", "own")

NAME_LENGTH = 40
STEPS = {"next-profile": 1, "previous-profile": -1}
RESERVED = {*STYLES, "next", "off", *STEPS}


def _number(low, high):
    return lambda v: type(v) in (int, float) and low <= v <= high


def _color(v):
    return type(v) is int and 0 <= v <= 0xFFFFFF


_VALID = {
    "direction": _number(0, 360), "size": _number(100, 2000), "thickness": _number(60, 400), "fade_time": _number(.2, 20),
    "edges": lambda v: type(v) is int and 0 <= v <= 2,
    "seconds": _number(.1, 60), "randomness": _number(0, 100), "gain": _number(-18, 30),
    "release": _number(.01, 2), "brightness": _number(0, 100), "idle_minutes": _number(0, 240),
    "constant_seed": lambda v: type(v) is int, "speed": _number(100, 10000),
    "colors": lambda v: isinstance(v, list) and v and all(map(_color, v)),
    "solid": _color,
    "mode": lambda v: v in ("shared", "key", "cycle", "solid"),
    "key": lambda v: isinstance(v, list) and len(v) == 2 and all(type(x) is int for x in v)
    and 0 <= v[0] < 6 and 0 <= v[1] < 22,
}


def _merge(defaults, raw, where, problems):
    result = copy.deepcopy(defaults)
    if not isinstance(raw, dict):
        problems.append(where)
        return result
    for key, default in defaults.items():
        if key not in raw:
            continue
        if isinstance(default, dict):
            result[key] = _merge(default, raw[key], f"{where}{key}.", problems)
        elif _VALID.get(key, lambda v: type(v) is bool)(raw[key]):
            result[key] = copy.deepcopy(raw[key])
        else:
            problems.append(where + key)
    for key in raw.keys() - defaults.keys():  # from a newer version, so saving here doesn't lose it
        result[key] = copy.deepcopy(raw[key])
    return result


def _look(style, raw, where, problems):
    """Validate the settings of one style, live or in a profile. A new kind of look plugs in here."""
    values = _merge(DEFAULTS[style], raw, where, problems)
    if style == "ice":
        values["colors"] = values["colors"][:1]
    return values


def valid_name(name, taken=()):
    """Return the name to store. `taken` holds casefolded names. Raises ValueError with the reason."""
    name = name.strip() if isinstance(name, str) else ""
    if not 1 <= len(name) <= NAME_LENGTH or not name.isprintable():
        raise ValueError(f"A name needs 1 to {NAME_LENGTH} characters.")
    if name.casefold() in RESERVED:
        raise ValueError(f"{name} is a built-in name. Choose another one.")
    if name.casefold() in taken:
        raise ValueError(f"There is already a profile called {name}.")
    return name


def names(data, besides=None):
    return {p["name"].casefold() for p in data["profiles"] if p is not besides}


def free_name(data, name):
    """The name itself, or with a number if a profile already uses it."""
    taken, base, number = names(data), name, 2
    while name.casefold() in taken:
        end = f" {number}"
        name, number = base[:NAME_LENGTH - len(end)].rstrip() + end, number + 1
    return name


def _profiles(raw, problems):
    """Keep the good profiles and report the others by name."""
    good, taken = [], set()
    if not isinstance(raw, list):
        problems.append("profiles")
        return good
    for number, entry in enumerate(raw, 1):
        found = []
        try:
            name = valid_name(entry["name"], taken)
            if type(entry.get("favorite", False)) is not bool or entry["style"] not in STYLES:
                raise ValueError
            values = _look(entry["style"], entry["settings"], "", found)
            if found:
                raise ValueError
        except (AttributeError, KeyError, TypeError, ValueError):
            name = entry.get("name") if isinstance(entry, dict) else None
            problems.append(f"profile {name[:NAME_LENGTH]!r}" if isinstance(name, str) else f"profile number {number}")
            continue
        taken.add(name.casefold())
        good.append({**copy.deepcopy(entry), "name": name, "favorite": entry.get("favorite", False), "settings": values})
    return good


def _rules(raw, problems):
    """App rules: {app: style key or profile name}. The name may belong to a deleted profile."""
    good, taken = {}, set()
    if not isinstance(raw, dict):
        problems.append("apps")
        return good
    for app, target in raw.items():
        if app.isprintable() and 1 <= len(app) <= 255 and app.casefold() not in taken and isinstance(target, str) \
                and 1 <= len(target) <= NAME_LENGTH:
            taken.add(app.casefold())
            good[app] = target
        else:
            problems.append(f"rule for {app[:NAME_LENGTH]!r}")
    return good


def _devices(raw, problems):
    """{device id: how it behaves}. Values that make no sense are replaced one by one."""
    good = {}
    if not isinstance(raw, dict):
        problems.append("devices")
        return good
    for name, entry in list(raw.items())[:100]:
        entry = entry if isinstance(entry, dict) else {}
        checks = {"mode": lambda v: v in WAYS, "style": lambda v: v in STYLES, "brightness": _VALID["brightness"]}
        good[name] = {key: entry[key] if key in entry and isinstance(entry[key], type(DEVICE[key])) and valid(entry[key])
                      else DEVICE[key] for key, valid in checks.items()}
        if good[name] != entry:
            problems.append(f"device {name[:NAME_LENGTH]!r}")
    return good


def clean(raw):
    """Return complete, valid settings and the names of any values that had to be replaced."""
    problems = []
    if not isinstance(raw, dict) or not any(style in raw for style in STYLES):
        raise ValueError("This is not a V4 Lighting settings file.")
    try:
        raw = copy.deepcopy(raw)
    except RecursionError:
        raise ValueError("Its lists lie too deep in each other.") from None
    aurora = raw.get("aurora")
    if isinstance(aurora, dict):
        earlier = raw.get("random")
        for key, value in earlier.items() if isinstance(earlier, dict) else ():  # files from before "random" joined Aurora
            if key in ("per_key", "fade"):
                aurora.setdefault(key, value)
        aurora.setdefault("pad", {"colors": aurora.get("colors")})
        raw.pop("random", None)
    data = {**raw, "app": _merge(DEFAULTS["app"], raw.get("app", {}), "app.", problems)}
    for style in STYLES:
        data[style] = _look(style, raw.get(style, {}), f"{style}.", problems)
    data["profiles"] = _profiles(raw.get("profiles", []), problems)
    data["apps"] = _rules(raw.get("apps", {}), problems)
    data["devices"] = _devices(raw.get("devices", {}), problems)
    data["desk"], damaged = desk.clean(raw.get("desk"))
    problems += damaged
    lights = raw.get("lights", {})  # {backend in devices/: its options}, which each backend checks itself
    data["lights"] = {name: options for name, options in lights.items() if isinstance(options, dict)} if isinstance(lights, dict) else {}
    if data["lights"] != lights:
        problems.append("lights")
    data["profile"] = data["profile"] if data.get("profile") in [p["name"] for p in data["profiles"]] else ""
    data["undo"], last = None, raw.get("undo")
    if last:
        try:
            if last["selected"] in (*STYLES, "off") and last["style"] in STYLES:
                data["undo"] = {**last, "settings": _look(last["style"], last["settings"], "undo.", problems)}
        except (KeyError, TypeError):
            problems.append("undo")
    return data, problems


def prepare(path, text, sync=True):
    """Write the new content beside the file, for replace(). Only this can fail for want of space, and then it leaves nothing.
    `sync` waits until it is on the disk: some file systems have an empty file under the new name after a power cut otherwise."""
    path = Path(path)
    temp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        with open(temp, "w", encoding="utf-8", errors="backslashreplace") as file:  # half a character becomes its JSON escape again
            file.write(text)
            if sync:
                file.flush()
                os.fsync(file.fileno())
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    return temp


def write(path, text):
    """Replace a file in one step, so a reader never sees half of it."""
    replace(prepare(path, text), Path(path))


def replace(temp, path):
    for attempt in range(10):
        try:
            temp.replace(path)
            return
        except PermissionError:  # Windows, while another process has it open
            if attempt == 9:
                temp.unlink()
                raise
            time.sleep(.005)


def read(path=CONFIG):
    try:
        return clean(json.loads(Path(path).read_text(encoding="utf-8-sig")))
    except UnicodeDecodeError as error:
        raise ValueError(str(error)) from error


def load(previous=DEFAULTS):
    """Load the saved settings, or `previous` if the file is unreadable. A damaged file is kept as
    profiles.broken.json, never lost."""
    if not CONFIG.exists():
        save(previous)
    try:
        data, problems = read()
    except ValueError as error:
        data, problems = clean(previous)[0], [str(error)]
    if problems:
        shutil.copyfile(CONFIG, CONFIG.with_name("profiles.broken.json"))
        logging.warning("Replaced invalid settings with defaults: %s", ", ".join(problems))
    return data, problems


def save(data):
    write(CONFIG, json.dumps(data, indent=2))


def stamp(path=CONFIG):
    """Changes whenever the file is written, even with the same content. None if there is no file."""
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return None


def selected():
    try:
        style = SELECTION.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return "sync"
    return style if style in STYLES or style == "off" else "sync"


def select(style):
    if style == "next":
        order, current = list(STYLES), selected()
        style = order[(order.index(current) + 1) % len(order)] if current in order else order[0]
    write(SELECTION, style)
    return style


# Profiles

def profile(data, name):
    return next((p for p in data["profiles"] if p["name"].casefold() == name.strip().casefold()), None)


def target_name(target):
    """What to call a style or profile an app rule points to."""
    return STYLES[target][1] if target in STYLES else target


def in_order(data):
    """Profiles as shown and cycled: favorites first, each group in the user's order."""
    return sorted(data["profiles"], key=lambda p: not p["favorite"])


def neighbor(data, step):
    """The profile after or before the last applied one, among the favorites if there are any."""
    ring = [p for p in data["profiles"] if p["favorite"]] or data["profiles"]
    place = next((i for i, p in enumerate(ring) if p["name"] == data["profile"]), -1 if step > 0 else 0)
    return ring[(place + step) % len(ring)] if ring else None


def unsaved(data, style, values):
    """True if these settings exist nowhere else: no profile has them and they are not the defaults."""
    return values != DEFAULTS[style] and all(p["settings"] != values for p in data["profiles"] if p["style"] == style)


def put(data, style, values):
    """Replace the live settings of a style and remember the earlier ones for undo.

    Unsaved work already waiting there is only given up for newer unsaved work, so stepping through
    profiles after an edit can still be undone."""
    old, live = data["undo"], data[style]
    if not (old and unsaved(data, old["style"], old["settings"])) or unsaved(data, style, live):
        data["undo"] = {"selected": selected(), "profile": data["profile"], "style": style, "settings": live}
    data[style] = copy.deepcopy(values)


def undo(data):
    """Bring back what the last profile replaced. Returns the style to select. Undoing twice redoes."""
    back, data["undo"] = data["undo"], None
    put(data, back["style"], back["settings"])
    data["profile"] = back.get("profile") if back.get("profile") in [p["name"] for p in data["profiles"]] else ""
    return back["selected"]


def apply(data, found):
    put(data, found["style"], found["settings"])
    data["profile"] = found["name"]


def choose(what):
    """Carry out --select. Returns the name of what is now selected, or raises ValueError."""
    if what in STYLES or what in ("next", "off"):
        return select(what)
    data, _ = load()
    found = neighbor(data, STEPS[what]) if what in STEPS else profile(data, what)
    if not found:
        raise ValueError("no profiles are saved yet" if what in STEPS else
                         f"there is no style or profile called {what!r}. Styles: {', '.join(STYLES)}. Profiles: "
                         + (", ".join(p["name"] for p in in_order(data)) or "none"))
    apply(data, found)
    save(data)
    select(found["style"])
    return found["name"]


# Files

def read_profiles(path):
    """The profiles in an exported file, either a single profile or all settings, and the bad ones."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError as error:
        raise ValueError(str(error)) from error
    problems = []
    if not isinstance(raw, dict) or not raw.get("profiles"):
        raise ValueError("There are no profiles in this file.")
    return _profiles(raw["profiles"], problems), problems


def combine(old, new):
    """Imported settings, plus the profiles and app rules only the current ones have."""
    data = copy.deepcopy(new)
    for entry in old["profiles"]:
        if not any(all(entry[key] == p[key] for key in ("name", "style", "settings")) for p in new["profiles"]):
            data["profiles"].append({**copy.deepcopy(entry), "name": free_name(data, entry["name"])})
    apps = {app.casefold() for app in new["apps"]}
    data["apps"].update({app: target for app, target in old["apps"].items() if app.casefold() not in apps})
    return data
