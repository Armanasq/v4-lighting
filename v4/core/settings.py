"""Saved settings: one validated profiles.json next to the app, so the folder stays portable."""
import copy
import json
import logging
import os
import shutil
import time
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[2]
CONFIG = FOLDER / "profiles.json"
SELECTION = FOLDER / "style.txt"

# Shortcut number, name, one-line description. The order is the Ctrl+Menu cycle order.
STYLES = {
    "sync": (1, "Synced Rainbow", "The whole keyboard and mousepad move through one palette together."),
    "aurora": (2, "Per-Key Aurora", "Every key drifts through the palette on its own clock."),
    "ember": (3, "Ember", "A slow glow, like a fire settling."),
    "ice": (4, "Ice Blue", "One steady color."),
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
    "drop": {"seconds": 1.6, "colors": [0x00DFFF, 0x367AFF, 0x865BFF, 0xA0FFED], "echo": True},
    "music": {"seconds": 1.0, "colors": [0x00C5FF, 0x36FF99, 0xFFDC42, 0xFF4267], "gain": 0, "release": .14},
    "app": {"brightness": 100, "idle_minutes": 0},
}


def _number(low, high):
    return lambda v: type(v) in (int, float) and low <= v <= high


def _color(v):
    return type(v) is int and 0 <= v <= 0xFFFFFF


_VALID = {
    "seconds": _number(.1, 60), "randomness": _number(0, 100), "gain": _number(-18, 30),
    "release": _number(.01, 2), "brightness": _number(0, 100), "idle_minutes": _number(0, 240),
    "constant_seed": lambda v: type(v) is int,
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
    return result


def clean(raw):
    """Return complete, valid settings and the names of any values that had to be replaced."""
    problems = []
    if not isinstance(raw, dict) or not any(style in raw for style in STYLES):
        raise ValueError("This is not a V4 Lighting settings file.")
    raw = copy.deepcopy(raw)
    aurora = raw.get("aurora")
    if isinstance(aurora, dict):
        for key, value in (raw.get("random") or {}).items():  # files from before "random" joined Aurora
            if key in ("per_key", "fade"):
                aurora.setdefault(key, value)
        aurora.setdefault("pad", {"colors": aurora.get("colors")})
    data = _merge(DEFAULTS, raw, "", problems)
    data["ice"]["colors"] = data["ice"]["colors"][:1]
    return data, problems


def write(path, text):
    """Replace a file in one step, so a reader never sees half of it."""
    path = Path(path)
    temp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    temp.write_text(text, encoding="utf-8")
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


def load():
    """Load settings at startup. A damaged file is kept as profiles.broken.json, never lost."""
    if not CONFIG.exists():
        save(DEFAULTS)
    try:
        data, problems = read()
    except ValueError as error:
        data, problems = copy.deepcopy(DEFAULTS), [str(error)]
    if problems:
        shutil.copyfile(CONFIG, CONFIG.with_name("profiles.broken.json"))
        logging.warning("Replaced invalid settings with defaults: %s", ", ".join(problems))
    return data, problems


def save(data):
    write(CONFIG, json.dumps(data, indent=2))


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
