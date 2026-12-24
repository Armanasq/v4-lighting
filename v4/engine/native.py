"""The rendering engine from Python. native/engine.c does the work; this builds, loads and feeds it.

    engine = Engine([scene.BLACKWIDOW_V4, scene.GOLIATHUS], scene.DESK)
    frames = engine.render({"pattern": "wave", "seconds": 5}, time.monotonic())
    frames["1532:0287"]    # bytes: rows x columns x 3, as Light.draw() wants them

A look is a dict: "pattern", and optionally "colors", "brightness" (0 to 1), "keys" (key names to
colors shown on top) and any parameter of the pattern. What is left out is the pattern's default.
`patterns()` lists every pattern with the parameters it uses, for building controls.
"""
import ctypes
import functools
import hashlib
import importlib.util
import math
import os
import platform
import shutil
import subprocess
import sys
from ctypes import POINTER, Structure, byref, c_char_p, c_double, c_float, c_int, c_int32, c_int64, c_size_t, c_uint32, c_void_p
from dataclasses import dataclass
from pathlib import Path

from ..core import scene
from ..core.layout import KEYS

NATIVE = Path(__file__).resolve().parent.parent / "native"
SOURCES = [NATIVE / "engine.c", NATIVE / "engine.h"]
FLAGS = ["-std=c11", "-O3", "-Wall", "-Wextra", "-Werror", "-ffp-contract=off", "-fstack-protector-strong",
         "-fvisibility=hidden", "-shared"]
COLORS, PARAMETERS = 64, 30


class EngineError(Exception):
    """The engine could not be built or loaded. The message says why."""


def build(target=None):
    """Compile the engine on first use, next to the light driver. The name holds a hash of the source.

    `target` cross-compiles with zig, for example "x86_64-windows-gnu".
    """
    windows = "windows" in target if target else sys.platform == "win32"
    flags = [*FLAGS, *([] if windows else ["-fPIC", "-D_FORTIFY_SOURCE=2"]), *(["-target", target] if target else [])]
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in SOURCES) + " ".join(flags).encode()).hexdigest()[:12]
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "v4-lighting"
    path = cache / f"engine-{target or platform.machine()}-{digest}{'.dll' if windows else '.so'}"
    if path.exists():
        return path
    compiler = next(([found] for found in map(shutil.which, ("cc", "gcc", "clang")) if found), None)
    if target or not compiler:
        if not importlib.util.find_spec("ziglang"):
            raise EngineError("The lighting engine needs a C compiler to be built" +
                              (". Run: py -m pip install ziglang" if windows else ""))
        compiler = [sys.executable, "-m", "ziglang", "cc"]
    temp = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        cache.mkdir(parents=True, exist_ok=True)
        result = subprocess.run([*compiler, *flags, "-o", str(temp), str(SOURCES[0]), *([] if windows else ["-lm"])],
                                capture_output=True, text=True)
        if result.returncode:
            errors = [line.strip() for line in result.stderr.splitlines() if "error" in line]
            raise EngineError("The lighting engine could not be built: " + (errors or ["no details given"])[0])
        temp.replace(path)
    except OSError as error:
        if not path.exists():  # on Windows another process may have just put it there, and hold it open
            raise EngineError(f"The lighting engine could not be built: {error}") from None
    finally:
        for left in cache.glob(temp.stem + "*"):  # zig leaves a .pdb and a .lib beside a .dll
            if left != path:
                left.unlink(missing_ok=True)
    return path


class _Device(Structure):
    _fields_ = [(n, c_double) for n in ("x", "y", "width", "height", "angle", "early", "smooth")]


class _Led(Structure):
    _fields_ = [(n, c_int32) for n in ("device", "row", "column", "zone", "first", "points")]


class _Layout(Structure):
    _fields_ = [("devices", POINTER(_Device)), ("leds", POINTER(_Led)), ("points", POINTER(c_double)),
                *((n, c_int32) for n in ("device_count", "led_count", "point_count", "reserved")),
                *((n, c_double) for n in ("left", "top", "right", "bottom"))]


class _Look(Structure):
    _fields_ = [("pattern", c_uint32), ("count", c_uint32), ("colors", c_uint32 * COLORS),
                ("value", c_double * PARAMETERS), ("brightness", c_double)]


class _Parameter(Structure):
    _fields_ = [("name", c_char_p), ("label", c_char_p), ("unit", c_char_p), ("kind", c_int64)]


class _Range(Structure):
    _fields_ = [(n, c_double) for n in ("low", "high", "standard")]


class _Pattern(Structure):
    _fields_ = [("name", c_char_p), ("label", c_char_p), ("about", c_char_p), ("reacts", c_int32), ("palette", c_int32),
                ("count", c_uint32), ("colors", c_uint32 * 8), ("reserved", c_uint32), ("range", _Range * PARAMETERS)]


@dataclass(frozen=True)
class Parameter:
    name: str
    label: str
    unit: str
    kind: str       # number, switch, choice, color or whole
    choices: tuple  # a choice is set by its position in here
    low: float
    high: float
    default: float


@dataclass(frozen=True)
class Pattern:
    id: int
    name: str
    label: str
    about: str
    reacts: str     # "", "keys" or "sound"
    palette: str    # unused, loop (back to the first), ramp (first to last) or any
    colors: tuple
    parameters: dict


@functools.lru_cache(maxsize=1)
def library():
    path = build()
    try:
        lib = ctypes.CDLL(str(path))
    except OSError as error:
        raise EngineError(f"The lighting engine could not be loaded: {error}") from None
    for name, result, arguments in (
            ("create", c_void_p, []), ("destroy", None, [c_void_p]), ("calming", c_int, [c_void_p]),
            ("pattern", POINTER(_Pattern), [c_uint32]), ("parameter", POINTER(_Parameter), [c_uint32]),
            ("layout", c_int, [c_void_p, POINTER(_Layout)]), ("press", None, [c_void_p, c_int32, c_double]),
            ("touch", None, [c_void_p, c_double, c_double, c_double, c_double]),
            ("bands", None, [c_void_p, POINTER(c_float), c_size_t]),
            ("overlay", c_int, [c_void_p, POINTER(c_int32), c_size_t]),
            ("render", c_int, [c_void_p, POINTER(_Look), c_double, c_char_p, c_size_t])):
        function = getattr(lib, "v4e_" + name)
        function.restype, function.argtypes = result, arguments
    return lib


def _table(function):
    rows = []
    while entry := function(len(rows)):
        rows.append(entry.contents)
    return rows


@functools.lru_cache(maxsize=1)
def _parameters():
    return _table(library().v4e_parameter)


@functools.lru_cache(maxsize=1)
def patterns():
    """Every pattern by name, in the engine's order."""
    found = {}
    for p in _table(library().v4e_pattern):
        parameters = {}
        for info, r in zip(_parameters(), p.range):
            if r.low < r.high:
                name, label, unit = info.name.decode(), info.label.decode(), info.unit.decode()
                kind = ("number", "switch", "choice", "color", "whole")[info.kind]
                choices = tuple(unit.split("|")) if kind == "choice" else ()
                parameters[name] = Parameter(name, label, "" if choices else unit, kind, choices, r.low, r.high, r.standard)
        name = p.name.decode()
        found[name] = Pattern(len(found), name, p.label.decode(), p.about.decode(), ("", "keys", "sound")[p.reacts],
                              ("unused", "loop", "ramp", "any")[p.palette], tuple(p.colors[:p.count]), parameters)
    return found


def key_name(label, column):
    """A key's name in a look's "keys": its label, "Space", or KP and the label on the number pad."""
    return ("KP" + label if column >= 18 else label) or "Space"


def _zone(row, x):
    return 5 if x < 1 else 4 if x >= 19.75 else 3 if x >= 16.5 else 2 if row == 0 else 1


_ZONES = {(row, column): _zone(row, x) for _, row, column, x, *_ in KEYS}
_NAMES = {}
for _label, _row, _column, *_ in KEYS:
    _NAMES.setdefault(key_name(_label, _column), []).append((_row, _column))


class Engine:
    """Draws looks on a desk of devices. Use one engine from one thread."""
    def __init__(self, devices, places=None, desk=None, early=None, smooth=None):
        self._lib, self.devices = library(), []
        self._engine = self._lib.v4e_create()
        if not self._engine:
            raise MemoryError("The lighting engine needs about 4 MB")
        self.arrange(devices, places, desk, early, smooth)

    def __del__(self):
        if getattr(self, "_engine", None):
            self._lib.v4e_destroy(self._engine)
            self._engine = None

    def arrange(self, devices, places=None, desk=None, early=None, smooth=None):
        """Set what is where. Cheap enough to call while something is dragged; the effect goes on.

        places: {device id: scene.Place}, the desk's center where missing. List the main device first.
        desk: (left, top, right, bottom) in mm; None is 20 mm around everything within 1 m of the first device.
        early: {device id: seconds} for lights that respond late.
        smooth: {device id: seconds} of averaging for lights that update slowly, about 3 / updates per second.
        """
        places, early, smooth = places or {}, early or {}, smooth or {}
        boxes, leds, points = [], [], []
        for number, device in enumerate(devices):
            place = places.get(device.id) or scene.Place()
            boxes.append(_Device(place.x, place.y, device.width, device.height, place.angle,
                                 early.get(device.id, 0.), smooth.get(device.id, 0.)))
            for led, where in scene.on_desk(device, place):
                zone = _ZONES.get((led.row, led.column), 1) if device.kind == "keyboard" else 6 + number
                leds.append(_Led(number, led.row, led.column, zone, len(points) // 2, len(where)))
                for point in where:
                    points.extend(point)
        layout = _Layout((_Device * len(boxes))(*boxes), (_Led * len(leds))(*leds), (c_double * len(points))(*points),
                         len(boxes), len(leds), len(points) // 2, 0, *(desk or (0, 0, 0, 0)))
        if self._lib.v4e_layout(self._engine, byref(layout)):
            raise ValueError("The engine takes 1 to 32 devices with up to 4096 light points, all within 10 m")
        if list(devices) != self.devices:
            self._index = {(devices[k.device].id, k.row, k.column): i for i, k in enumerate(leds)}
            self._out = ctypes.create_string_buffer(len(leds) * 3)
            self._cells = {device.id: self._fill(device) for device in devices}
            self.devices, self._given = list(devices), None

    def _fill(self, device):
        """The LED that each cell of a device's frame shows. A cell whose light is missing from the
        geometry (media keys, for example) takes the nearest one's color instead of staying dark."""
        def nearest(r, c):
            led = min(device.leds, key=lambda k: math.hypot(k.row - r, k.column - c))
            return self._index[device.id, led.row, led.column]
        return [self._index[key] if (key := (device.id, r, c)) in self._index else nearest(r, c)
                for r in range(device.rows) for c in range(device.columns)]

    def press(self, device, row, column, now):
        """A key went down."""
        led = self._index.get((device, row, column))
        if led is not None:
            self._lib.v4e_press(self._engine, led, now)

    def touch(self, x, y, now, strength=1.):
        """The same anywhere on the desk, in mm: a mouse click, or a test from the window."""
        self._lib.v4e_touch(self._engine, x, y, strength, now)

    def bands(self, levels):
        """The latest sound levels, 0 to 1, low to high notes. The last ones given stay until the next."""
        self._lib.v4e_bands(self._engine, (c_float * len(levels))(*levels), len(levels))

    def render(self, look, now):
        """One frame: {device id: bytes, rows x columns x 3}."""
        if look != self._given:
            self._take(look)
        if self._lib.v4e_render(self._engine, byref(self._look), now, self._out, len(self._out)):
            raise EngineError("The lighting engine refused a frame")
        data = self._out.raw
        colors = [data[i:i + 3] for i in range(0, len(data), 3)]
        return {name: b"".join([colors[i] for i in cells]) for name, cells in self._cells.items()}

    def _take(self, look):
        pattern = patterns().get(look.get("pattern"))
        if not pattern:
            raise ValueError(f"There is no pattern named {look.get('pattern')!r}")
        colors, raw = list(look.get("colors") or ())[:COLORS], _Look()
        raw.pattern, raw.count, raw.brightness = pattern.id, len(colors), look.get("brightness", 1.)
        raw.colors[:len(colors)] = colors
        raw.value[:] = [look.get(p.name.decode(), math.nan) for p in _parameters()]
        overlay = (c_int32 * len(self._index))(*[-1] * len(self._index))
        for names, color in look.get("keys", {}).items():
            for name in names.split():
                if name not in _NAMES:
                    raise ValueError(f"There is no key named {name!r}")
                for device in self.devices:
                    for place in _NAMES[name] if device.kind == "keyboard" else ():
                        if (device.id, *place) in self._index:
                            overlay[self._index[(device.id, *place)]] = color
        self._look, self._given = raw, dict(look)
        self._lib.v4e_overlay(self._engine, overlay, len(overlay))

    @property
    def calming(self):
        """Whether the last frame was smoothed because it flashed too fast to be safe."""
        return bool(self._lib.v4e_calming(self._engine))


def grid(frame, columns):
    """A device's frame as rows of (r, g, b)."""
    cells = [tuple(frame[i:i + 3]) for i in range(0, len(frame), 3)]
    return [cells[i:i + columns] for i in range(0, len(cells), columns)]


def from_style(style, settings):
    """The look that stands for one of the app's first six styles and its saved settings."""
    p = settings[style]
    look = {"pattern": style, "colors": p["colors"], "seconds": p["seconds"]}
    if style in ("ember", "ice"):
        look["pattern"] = "sync"
    elif style == "drop":
        look["echo"] = .36 if p["echo"] else 0.
    elif style == "music":  # its levels arrive already tracked, so the engine leaves them alone
        look.update(attack=0., release=0., floor=0., auto_gain=0.)
    elif style == "aurora":
        look.update(randomness=p["randomness"] / 100 if p["random_next"] else 0., per_key=float(p["per_key"]))
        if p["constant"]:
            look.update(pattern="fixed", seed=p["constant_seed"] % 1000000)
        elif p["hold"]:
            look.update(pattern="steps", softness=1 / 3 if p["fade"] else 0.)
        else:
            look["pattern"] = "drift" if p["independent"] else "cycle"
    return look
