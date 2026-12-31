"""The rendering engine from Python. native/engine.c does the work; this builds, loads and feeds it.

    engine = Engine([scene.BLACKWIDOW_V4, scene.GOLIATHUS], scene.DESK)
    frames = engine.render({"pattern": "wave", "seconds": 5}, time.monotonic())
    frames["1532:0287"]    # bytes: rows x columns x 3, as Light.draw() wants them

A look is a dict: "pattern", and optionally "colors", "brightness" (0 to 1), "keys" (key names to
colors shown on top) and any parameter of the pattern. What is left out is the pattern's default.
`patterns()` lists every pattern with the parameters it uses, for building controls.

A look can instead have "layers", a list of such looks from bottom to top, and "tempo", which is how
fast time runs for them. A layer may also have
    "id"       its water, presses and phase stay with it when layers are moved
    "on"       False leaves it out
    "opacity"  0 to 1. A layer has no "brightness"
    "blend"    one of BLENDS
    "lights"   where it shows, everywhere if left out. A list of {"device": id, "keys": [names]}, or "group"
               (one of core/layout.py's GROUPS, or of core/scene.py's KINDS) or "cells" ([[row, column], ...]) in place of "keys", or the device alone, or
               no device for all of them
    "from"     for the Follow pattern, one light in the same form
    "picture"  for the Picture pattern, which one and how it lies, see core/pictures.py. The Screen pattern shows what see() was given
    "paint"    like "keys" for single lights of one device: [{"device", "cells", "color"}]
    "play"     for a layer that a timeline moves, see core/timelines.py: a number, another one for each time that it starts. What changes
               in it shows at once, where everything else fades in for .4 s
A layer above the bottom one is see-through where its pattern shows nothing, unless it has a "background".
A look may come from a file that somebody edited: what is unknown in it or not connected is left out.
"""
import contextlib
import copy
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
import sysconfig
import tempfile
import threading
from ctypes import POINTER, Structure, byref, c_char_p, c_double, c_float, c_int, c_int32, c_int64, c_size_t, c_uint32, c_void_p
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from ..core import ambient, paths, pictures, scene
from ..core.layout import GROUPS, NAMES
from ..core.waves import Front
from . import made

NATIVE = Path(__file__).resolve().parent.parent / "native"
SOURCES = [NATIVE / "engine.c", NATIVE / "engine.h", NATIVE / "storm.h", NATIVE / "games.h", NATIVE / "scenes.h", NATIVE / "music.h", NATIVE / "pointer.h", NATIVE / "strips.h"]
FLAGS = ["-std=c11", "-O3", "-Wall", "-Wextra", "-Werror", "-ffp-contract=off", "-fstack-protector-strong",
         "-fvisibility=hidden", "-shared"]
PREBUILT = NATIVE / "prebuilt"  # for Windows, which seldom has a C compiler
SHIPPED = "-target", "x86_64-windows-gnu", "-mcpu=x86_64_v2", "-s"  # for 64-bit processors since 2009, and no path of who built it inside
COLORS, VALUES, LAYERS, DEVICES, POINTS = 64, 96, 16, 32, 4096  # VALUES: room for parameters, V4E_VALUES of engine.h. The library says how many there are
FARTHEST = 30000  # mm from the middle of the desk. A light farther away counts as there
BLENDS = "normal", "add", "lighten", "multiply", "screen"
SENSES = (16, "keys"), (32, "sound"), (64, "pointer"), (128, "screen")  # V4E_AND_KEYS and so on
SHOWN, BELOW = -1, -2  # on a light: the pattern, or what is below


class EngineError(Exception):
    """The engine could not be built or loaded. The message says why."""


_built = set()  # by this process: these are not built again, whatever is wrong with them
_building = threading.Lock()


def _loads(path):
    """Whether the system can use this library. Not if a power failure cut it off or it was built on another system."""
    try:
        ctypes.CDLL(str(path))
        return True
    except OSError:
        return False


def _source(sources):
    """What the sources say, however Git wrote their line ends on this computer."""
    return b"".join(p.read_bytes().replace(b"\r\n", b"\n") for p in sources)


def prebuilt(sources=None):
    """Where the library for 64-bit Windows lies that is shipped for these very sources."""
    sources = sources or SOURCES
    digest = hashlib.sha256(_source(sources) + " ".join(FLAGS).encode()).hexdigest()[:12]
    return PREBUILT / f"{sources[0].stem}-windows-x86_64-{digest}.dll"


def _compile(compiler, flags, source, path, windows):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:  # compilers may leave more than the library
            temp = Path(folder) / path.name
            result = subprocess.run([*compiler, *flags, "-o", str(temp), str(source), *([] if windows else ["-lm"])],
                                    capture_output=True, text=True)
            if result.returncode:
                errors = [line.strip() for line in result.stderr.splitlines() if "error" in line]
                raise EngineError("The lighting engine could not be built: " + (errors or ["no details given"])[0])
            temp.replace(path)
            _built.add(path)
    except OSError as error:
        if not path.exists():  # on Windows another process may have just put it there, and hold it open
            raise EngineError(f"The lighting engine could not be built: {error}") from None


def build(target=None, sources=None):
    """The engine's library: on Windows the one that is shipped, if it is of this source, else compiled on first use, next to the light
    driver. The name holds a hash of the source. music.py and room_light.py get theirs here too.

    `target` cross-compiles with zig, for example "x86_64-windows-gnu".
    """
    sources = sources or SOURCES
    windows = "windows" in target if target else sys.platform == "win32"
    if not target and sys.platform == "win32" and sysconfig.get_platform() == "win-amd64":
        shipped = prebuilt(sources)
        if shipped.exists() and _loads(shipped):
            return shipped
    flags = [*FLAGS, *([] if windows else ["-fPIC", "-D_FORTIFY_SOURCE=2"]), *(["-target", target] if target else [])]
    digest = hashlib.sha256(_source(sources) + " ".join(flags).encode()).hexdigest()[:12]
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "v4-lighting"
    path = cache / f"{sources[0].stem}-{target or platform.machine()}-{digest}{'.dll' if windows else '.so'}"
    shipped = PREBUILT / path.name
    if not target and shipped.exists() and _loads(shipped):  # a Linux package brings it ready-built, see packaging/linux
        return shipped
    with _building:  # two threads at once would compile it twice
        return _made(path, flags, sources, target, windows)


def _made(path, flags, sources, target, windows):
    """The library at `path`, compiled if it is not there."""
    if path.exists() and (target or path in _built or _loads(path)):
        return path
    compiler = next(([found] for found in map(shutil.which, ("cc", "gcc", "clang")) if found), None)
    if target or not compiler:
        if not importlib.util.find_spec("ziglang"):
            raise EngineError("The lighting engine's file for Windows is missing or does not load, and there is no C compiler to build it. Get a "
                              "fresh copy of V4 Lighting and use 64-bit Python, or run: py -m pip install ziglang" if windows else
                              "The lighting engine needs a C compiler to be built")
        compiler = [sys.executable, "-m", "ziglang", "cc"]
    elif not windows:
        with contextlib.suppress(EngineError):  # gcc can work on four parts at once, 8 seconds in place of 20. Other compilers refuse this at once
            _compile(compiler, [*flags, "-flto=4"], sources[0], path, windows)
            return path
    _compile(compiler, flags, sources[0], path, windows)
    return path


def warm():
    """Have the engine ready before it is asked for. Who asks for it is told if that fails."""
    with contextlib.suppress(EngineError):
        library()


def ship(sources=None):
    """Make the library in native/prebuilt anew, with zig, and remove those of earlier sources. See tests/prebuilt_check.py."""
    sources = sources or SOURCES
    path = prebuilt(sources)
    _compile([sys.executable, "-m", "ziglang", "cc"], [*FLAGS, *SHIPPED], sources[0], path, True)
    for old in PREBUILT.glob(f"{sources[0].stem}-*.dll"):
        if old != path:
            old.unlink()
    return path


class _Device(Structure):
    _fields_ = [(n, c_double) for n in ("x", "y", "width", "height", "angle", "early", "smooth", "brightness")]


class _Led(Structure):
    _fields_ = [(n, c_int32) for n in ("device", "row", "column", "zone", "first", "points", "around")]


class _Path(Structure):
    _fields_ = [*((n, c_double) for n in ("length", "grain", "again")), ("closed", c_int32), ("strip", c_int32)]


class _Layout(Structure):
    _fields_ = [("devices", POINTER(_Device)), ("leds", POINTER(_Led)), ("points", POINTER(c_double)),
                *((n, c_int32) for n in ("device_count", "led_count", "point_count", "reserved")),
                *((n, c_double) for n in ("left", "top", "right", "bottom")), ("places", POINTER(c_double)), ("paths", POINTER(_Path)), ("ways", POINTER(c_double))]


class _Look(Structure):
    _fields_ = [("pattern", c_uint32), ("count", c_uint32), ("colors", c_uint32 * COLORS),
                ("value", c_double * VALUES), ("opacity", c_double), *((n, c_int32) for n in ("blend", "solid", "slot", "from_", "play", "reserved"))]


KEYS, LOWEST = 61, 36  # of a piano, and the MIDI number of the first, C2


class Music(Structure):
    """What the sound is made of at one moment, as struct v4e_music in native/engine.h explains. Without arguments it is silence."""
    _fields_ = [*((n, c_double) for n in ("level", "energy", "bass", "middle", "treble", "kick", "snare", "hat", "tempo", "beat", "bar", "sure",
                                          "bright", "rough", "side", "wide", "drop")),
                ("chroma", c_double * 12), ("key", c_double * KEYS), ("left", c_double * 24), ("right", c_double * 24), ("wave", c_double * 128),
                *((n, c_uint32) for n in ("kicks", "snares", "hats")), ("presses", c_uint32 * KEYS)]


class _Parameter(Structure):
    _fields_ = [("name", c_char_p), ("label", c_char_p), ("unit", c_char_p), ("kind", c_int64)]


class _Range(Structure):
    _fields_ = [(n, c_double) for n in ("low", "high", "standard")]


class _Pattern(Structure):
    _fields_ = [("name", c_char_p), ("label", c_char_p), ("about", c_char_p), ("reacts", c_int32), ("palette", c_int32),
                ("count", c_uint32), ("colors", c_uint32 * 8), ("reserved", c_uint32), ("range", _Range * VALUES)]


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
    reacts: str     # "", "keys", "sound", "pointer" or "screen": what it waits for, and shows nothing without
    palette: str    # unused, loop (back to the first), ramp (first to last) or any
    colors: tuple
    parameters: dict
    hears: tuple    # what it answers, () or some of these. One that moves by itself can answer them too, which `reacts` doesn't say


@functools.lru_cache(maxsize=1)
def library():
    path = build()
    try:
        lib = ctypes.CDLL(str(path))
    except OSError as error:
        raise EngineError(f"The lighting engine could not be loaded: {error}") from None
    for name, result, arguments in (
            ("create", c_void_p, [c_uint32]), ("destroy", None, [c_void_p]), ("calming", c_int, [c_void_p]), ("middle", c_int, [c_void_p, c_int]),
            ("pattern", POINTER(_Pattern), [c_uint32]), ("parameter", POINTER(_Parameter), [c_uint32]),
            ("layout", c_int, [c_void_p, POINTER(_Layout)]), ("press", None, [c_void_p, c_int32, c_double]),
            ("touch", None, [c_void_p, *[c_double] * 5]),
            ("bands", None, [c_void_p, POINTER(c_float), c_size_t]), ("music", None, [c_void_p, POINTER(Music)]),
            ("pointer", None, [c_void_p, *[c_double] * 3]),
            ("follow", c_int, [c_void_p, c_uint32, POINTER(c_double), c_size_t]),
            ("overlay", c_int, [c_void_p, c_uint32, POINTER(c_int32), c_size_t, c_int]),
            ("picture", c_int, [c_void_p, c_uint32, POINTER(c_float), c_size_t]),
            ("cells", c_int, [c_char_p, *[c_int32] * 3, c_void_p, c_void_p]),
            ("weigh", c_int, [c_void_p, c_int32, *[c_void_p] * 3, c_int32, c_void_p]),
            ("render", c_int, [c_void_p, POINTER(_Look), c_size_t, *[c_double] * 3, c_char_p, c_size_t])):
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
                choices = tuple(unit.split("|"))[:int(r.high) + 1] if kind == "choice" else ()  # a pattern may have only the first of them
                parameters[name] = Parameter(name, label, "" if choices else unit, kind, choices, r.low, r.high, r.standard)
        name = p.name.decode()
        reacts = ("", "keys", "sound", "pointer", "screen")[p.reacts & 15]
        found[name] = Pattern(len(found), name, p.label.decode(), p.about.decode(), reacts,
                              ("unused", "loop", "ramp", "any")[p.palette], tuple(p.colors[:p.count]), parameters, (*((reacts,) if reacts else ()), *(kind for bit, kind in SENSES if p.reacts & bit)))
    # to the engine the same as a picture: its colors come with v4e_picture()
    found["saver"] = replace(found["picture"], name="saver", label="Screen saver", about="A world that plays over all lights, as on the page Screen saver.", parameters={})
    return found


def _number(value, default):
    """A saved value, or the default if it is no usable number."""
    return float(value) if isinstance(value, (int, float)) and math.isfinite(value) else default


NODE = -2 ** 31  # V4E_NODE
_ZONES = {place: number for number, places in enumerate(GROUPS.values(), 1) for place in places}


def _has_our_keys(device):
    """Key names and blocks mean something only on a keyboard laid out as core/layout.py says."""
    return device.kind == "keyboard" and _ZONES.keys() <= {(led.row, led.column) for led in device.leds}


class Engine:
    """Draws looks on a desk of devices. Use one engine from one thread.

    `layers` is the most a look may have. Each reserves 3 MB and uses about 1 of them.
    """
    def __init__(self, devices, places=None, desk=None, early=None, smooth=None, brightness=None, room=None, around=None, at=None, layers=LAYERS):
        self._lib, self.devices, self._slots, self._together, self.led = library(), [], [None] * layers, [], False
        self._pictures, self._played, self._moment = {}, {}, None  # {slot: (the layer's name in _slots, its "picture")}, {that name: [seconds, turns]}
        self._screens, self._seen, self._stands, self._watching = {}, None, None, {}  # {slot: the settings of its Screen pattern}, what see() was given, {slot: Watching}
        self._touches = []  # since the last picture
        self._made, self.locked, self.real, self.session = {}, False, False, None  # {slot: (pattern, its Show)}, see made.py. locked: whether the screen is, which some of them answer. real, session: see made.Base
        self._engine = self._lib.v4e_create(layers)
        if not self._engine:
            raise MemoryError("There is not enough memory for the lighting engine")
        self.arrange(devices, places, desk, early, smooth, brightness, room, around, at)

    def __del__(self):
        if getattr(self, "_engine", None):
            self._lib.v4e_destroy(self._engine)
            self._engine = None

    def arrange(self, devices, places=None, desk=None, early=None, smooth=None, brightness=None, room=None, around=None, at=None):
        """Set what is where. Cheap enough to call while something is dragged; the effect goes on.

        places: {device id: scene.Place}, the desk's center where missing. List the main device first.
        desk: (left, top, right, bottom) in mm; None is 20 mm around everything within 1 m of the first device.
        early: {device id: seconds} for lights that respond late.
        smooth: {device id: seconds} of averaging for lights that update slowly, about 3 / updates per second.
        brightness: {device id: 0 to 1}, on top of the one given to render().
        room: what core/room.py's lifted() gives, for the devices that don't lie flat on the desk. It goes before `places`.
        around: {device id: ((x, y), ...)} on the desk, for a device of one light: where a wave from a press or a beat can touch it,
            if that is more than its points.
        at: {device id: [((x, y), ...) of each light]}, or points as in `room`: where effects see the lights instead of where they are.
        """
        places, early, smooth, brightness, room, around = places or {}, early or {}, smooth or {}, brightness or {}, room or {}, around or {}
        self._early = [early.get(device.id, 0.) for device in devices]
        boxes, leds, points, real, ways, ways_of, self._paths = [], [], [], [], [], getattr(self, "_paths", {}), {}
        left, top, right, bottom = desk or (0, 0, 0, 0)
        self._desk = {"x": (left + right) / 2, "y": (top + bottom) / 2, "width": right - left, "height": bottom - top} if right > left else {}
        self._watching = {}
        self._areas, self._lying = [], None  # for pictures: each device's (kind, size and place if it is one light on the desk, points of its lights), and {slot: Lying}
        numbers = {device.id: number for number, device in enumerate(devices)}

        def near(values, most=FARTHEST):
            return [min(max(value, -most), most) for value in values] if values and max(max(values), -min(values)) > most else values
        # Where the lights are for the effects, {device id: [[(x, y, z), ...] of each light]}, and at which of them waves count: `middles`, or
        # for the only light of a device anywhere on a way, {device id: [(x, y, z), ...]}
        self.points, self.ways = {}, {}
        for number, device in enumerate(devices):
            place, zones = places.get(device.id) or scene.Place(), _ZONES if _has_our_keys(device) else {}
            lights, size = scene.on_desk(device, place), (device.width, device.height)
            if device.id in room:  # in the air it has no edge that water could meet
                lights, size = list(zip(device.leds, room[device.id])), (0, 0)
                place = scene.Place(*lights[0][1][0][:2])
            known, really = ways_of.get(device.id), [where for _, where in lights]
            if known and known[:2] == (device, really):  # nothing of it moved
                path = known[2]
            else:
                path = None if device.id == scene.NET else paths.path(device, really)  # a node is a place and lies on no way
            self._paths[device.id] = device, really, path
            if at and device.id in at:
                lights = list(zip(device.leds, at[device.id]))
            self.points[device.id] = [[(*point[:2], point[2] if len(point) > 2 else 0.) for point in where] for _, where in lights]
            alone = len(lights) == 1 and device.kind != "strip" and (*size, place)
            if alone and device.id in room:  # standing up it covers what its outline covers in the picture, and one point is no outline
                across, along = ([point[i] for point in lights[0][1]] for i in (-2, -1))
                alone = len(across) > 1 and (max(across) - min(across), max(along) - min(along), scene.Place((max(across) + min(across)) / 2, (max(along) + min(along)) / 2))
            self._areas.append(("node" if device.id == scene.NET or at and device.id in at else device.kind, alone, [[tuple(point[-2:]) for point in where] for _, where in lights]))
            if len(lights) == 1:
                self.ways[device.id] = [(*point, 0.) for point in around.get(device.id, ())] or self.points[device.id][0]
            boxes.append(_Device(*near((place.x, place.y, *size)), place.angle,
                                 early.get(device.id, 0.), smooth.get(device.id, 0.), brightness.get(device.id, 1.)))
            more, way = around.get(device.id, ()), iter(path.ways if path else ())
            for led, where in lights:
                zone = NODE if device.id == scene.NET else zones.get((led.row, led.column), 2 if zones and led.row == 0 else -5 if zones else 6 + numbers.get(device.id.removesuffix(scene.ONE), number))
                ways += [next(way, -1.) for _ in (*where, *more)] if path else [-1.] * (len(where) + len(more))  # below 0: on no way
                leds.append(_Led(number, led.row, led.column, zone, len(points) // 2, len(where), len(more)))
                for point in (*where, *more):
                    points.extend(point[-2:])
                    if room:
                        real.extend(point[:3] if len(point) > 2 else (*point, 0.))
        points, real = near(points, FARTHEST * (4 if room else 1)), near(real)  # the walls of a room lie in a row in the picture
        layout = _Layout((_Device * len(boxes))(*boxes), (_Led * len(leds))(*leds), (c_double * len(points))(*points),
                         len(boxes), len(leds), len(points) // 2, 0, *(desk or (0, 0, 0, 0)),
                         (c_double * len(real))(*real) if room else None,
                         (_Path * len(boxes))(*(_Path(p.length, p.grain, p.again, p.closed, device.kind == "strip") if p else _Path() for device, _, p in self._paths.values())),
                         (c_double * len(ways))(*ways))
        if self._lib.v4e_layout(self._engine, byref(layout)):
            raise ValueError(f"The engine takes 1 to {DEVICES} devices with up to {POINTS} light points")
        count = iter(range(len(leds)))
        self.spots = [light for device in devices for light in self.points[device.id]]  # the same, by the number of the light
        self.middles = {device.id: [self._lib.v4e_middle(self._engine, next(count)) for _ in device.leds] for device in devices}
        if list(devices) != self.devices:
            self._index = {(devices[k.device].id, k.row, k.column): i for i, k in enumerate(leds)}
            self._out = ctypes.create_string_buffer(len(leds) * 3)
            self._cells = {device.id: np.array([self._index.get((device.id, r, c), len(leds))  # one past the end is black
                                                for r in range(device.rows) for c in range(device.columns)], np.intp) for device in devices}
            self._ours = [device.id for device in devices if _has_our_keys(device)]
            self.devices, self._given, self._masks = list(devices), None, {}  # masks: {slot: what overlay it has}, while timelines run
        self._moved = bool(self._made)

    def press(self, device, row, column, now):
        """A key went down."""
        led = self._index.get((device, row, column))
        if led is not None:
            self._lib.v4e_press(self._engine, led, now)
            self._touch(*self.spots[led][0][:3], 1., now)

    def touch(self, x, y, now, strength=1., z=0.):
        """The same anywhere, in mm from the middle of the desk's top: a mouse click, or a test from the window."""
        self._lib.v4e_touch(self._engine, x, y, z, strength, now)
        self._touch(x, y, z, strength, now)

    def _touch(self, *touch):
        self._touches = [*self._touches[-15:], touch]   # also for one that first shows in the next picture
        for _, show in self._made.values():
            show.touch(*touch)

    def point(self, place, now):
        """The mouse pointer is at (x, y), 0 to 1 over all screens together, or None if nobody knows."""
        self._lib.v4e_pointer(self._engine, *(place or (math.nan, math.nan)), now)
        for _, show in self._made.values():
            show.point(place, now)

    def hands(self, idle, now):
        """Seconds without a key or the mouse, None if nobody knows, for the patterns of made.py."""
        for _, show in self._made.values():
            show.hands(idle, now)

    def ask(self, message):
        """What the user asks one of them for, {"pattern": its name, ...}."""
        for (_, pattern), show in self._made.values():
            if pattern == message.get("pattern"):
                show.ask(message)

    def see(self, seen, stands):
        """What the screens show: system.screen.Seen, or None if nobody knows. `stands` gives where they stand for a choice of them, as ambient.placed() does."""
        self._seen, self._stands = seen, stands
        for _, show in self._made.values():
            if show.wants:
                show.see(seen, stands)

    @property
    def looking(self):
        """Whether anything that it draws needs the screen now."""
        return bool(self._screens) or self.shows("wants")

    def shows(self, what):
        """Whether one of the patterns of made.py `wants` something or is `awake`, see there."""
        return any(getattr(show, what) for _, show in self._made.values())

    def bands(self, levels):
        """The latest sound levels, 0 to 1, low to high notes. The last ones given stay until the next."""
        self._lib.v4e_bands(self._engine, (c_float * len(levels))(*levels), len(levels))

    def music(self, now):
        """The latest Music, for all layers. It stays until the next."""
        self._lib.v4e_music(self._engine, byref(now))
        for _, show in self._made.values():
            show.music(now)

    def render(self, look, now, brightness=1., leader=None):
        """One frame: {device id: bytes, rows x columns x 3}. `leader` is the clock of another light, see engine/leader.py: layers that go
        through a rainbow together keep to it and not to their own time. `led` says whether there is one."""
        if self._moved:  # once for each frame, however often something moved since the last
            for _, show in self._made.values():
                show.arrange(self.stage())
            self._moved = False
        if look != self._given:
            self._take(look)
        self.led = False
        for slot, colors in self._together:
            turns = leader and [leader.turn(colors, now + early) for early in self._early]
            follows = bool(turns) and None not in turns
            self._lib.v4e_follow(self._engine, slot, (c_double * len(turns))(*turns) if follows else None, len(self._early))
            self.led |= follows
        if self._screens:
            self._watch(now)
        if self._pictures:
            self._show(now, _number(look.get("tempo"), 1.))
        self._touches = []
        for slot, (_, show) in self._made.items():
            colors = show.colors(now, self.locked).astype(np.float32)
            self._lib.v4e_picture(self._engine, slot, colors.ctypes.data_as(POINTER(c_float)), len(self._index))
        level = brightness * _number(look.get("brightness"), 1.)
        if self._lib.v4e_render(self._engine, self._looks, len(self._looks), _number(look.get("tempo"), 1.), level, now,
                                self._out, len(self._out)):
            raise EngineError("The lighting engine refused a frame")
        colors = np.frombuffer(self._out.raw + b"\0\0\0", "V3")
        return {name: colors[cells].tobytes() for name, cells in self._cells.items()}

    def _take(self, look):
        known, most = patterns(), len(self._slots)
        layers = [layer for layer in look.get("layers", [look]) if layer.get("on", True) and layer.get("pattern") in known][:most]
        layers = layers or [{"pattern": "map", "background": 0}]
        names = [("id", layer["id"]) if "id" in layer else ("place", i) for i, layer in enumerate(layers)]
        kept = [name if name in names else None for name in self._slots]
        runs = any(layer.get("play") for layer in layers)  # then this comes with every picture, so what stays the same is not done again
        self._masks = self._masks if runs else {}
        self._looks = (_Look * len(layers))()
        for raw, name, layer in zip(self._looks, names, layers):
            if name not in kept:
                kept[kept.index(None)] = name
            pattern, colors = known[layer["pattern"]], list(layer.get("colors") or ())[:COLORS]
            raw.pattern, raw.count, raw.colors[:len(colors)] = pattern.id, len(colors), colors
            raw.value[:len(_parameters())] = [_number(layer.get(p.name.decode()), math.nan) for p in _parameters()]
            raw.opacity, raw.solid, raw.slot = _number(layer.get("opacity"), 1.), "background" in layer, kept.index(name)
            raw.blend = BLENDS.index(layer["blend"]) if layer.get("blend") in BLENDS else 0
            raw.from_ = next(iter(self._lights(layer["from"])), -1) if "from" in layer else -1
            raw.play = layer.get("play", 0)
            mask = [layer.get(key) for key in ("lights", "keys", "paint")]
            if self._masks.get(raw.slot) == mask:
                continue
            overlay = (c_int32 * len(self._index))(*[BELOW if "lights" in layer else SHOWN] * len(self._index))
            for part in layer.get("lights", ()):
                for light in self._lights(part):
                    overlay[light] = SHOWN
            for keys, color in layer.get("keys", {}).items():
                for light in self._lights({"keys": keys.split()}):
                    overlay[light] = color
            for part in layer.get("paint", ()):  # single lights with a color each
                for light in self._lights(part):
                    overlay[light] = part["color"]
            self._lib.v4e_overlay(self._engine, raw.slot, overlay, len(overlay), bool(raw.play))
            if runs:
                self._masks[raw.slot] = mask
        # A timeline may stand still for many pictures. What it changes is made anew each time, see player.played(), so a flat copy is enough to notice
        given = {**look, "layers": [dict(layer) for layer in look["layers"]]} if runs and "layers" in look else copy.deepcopy(look)
        self._slots, self._given, before = kept, given, self._together
        shown = {raw.slot: (name, copy.deepcopy(layer["picture"]) if isinstance(layer.get("picture"), dict) else {})
                 for raw, name, layer in zip(self._looks, names, layers) if layer["pattern"] == "picture"}
        screens = {raw.slot: tuple(raw.value[i] if math.isfinite(raw.value[i]) else known["screen"].parameters[name].default for i, name in _shown())
                   for raw, layer in zip(self._looks, layers) if layer["pattern"] == "screen"}
        if screens != self._screens:
            self._watching = {slot: one for slot, one in self._watching.items() if screens.get(slot) == self._screens.get(slot)}
            self._screens = screens
        shows, self._made = self._made, {}
        for raw, name, layer in zip(self._looks, names, layers):
            if layer["pattern"] in made.SHOWS:
                pattern, old = known[layer["pattern"]], shows.get(raw.slot, ("", None))
                fresh = old[0] != (name, layer["pattern"])
                show = made.show(layer["pattern"], self.stage()) if fresh else old[1]
                show.real, show.session = self.real, self.session
                show.layer = layer
                show.tell({p.name: min(max(_number(layer.get(p.name), p.default), p.low), p.high) for p in pattern.parameters.values()}, layer.get("colors") or pattern.colors, _number(look.get("tempo"), 1.))
                for touch in self._touches if fresh else ():
                    show.touch(*touch)
                self._made[raw.slot] = (name, layer["pattern"]), show
        self._played = {name: played for name, played in self._played.items() if name in names}
        if shown != self._pictures:
            self._pictures, self._lying = shown, None
        self._together = [(raw.slot, tuple(layer.get("colors") or known["sync"].colors)) for raw, layer in zip(self._looks, layers) if layer["pattern"] == "sync"]
        for slot, _ in before:
            if not runs or slot not in dict(self._together):  # that it follows anew is a change, which fades
                self._lib.v4e_follow(self._engine, slot, None, 0)

    def stage(self):
        """Where all lights are, for the patterns of made.py."""
        numbers = [number for number, device in enumerate(self.devices) for _ in device.leds]
        many = np.array([len(spot) for spot in self.spots])
        middles = np.add.reduceat(np.array([point[:3] for spot in self.spots for point in spot], float), np.cumsum(many) - many) / many[:, None]
        return made.Stage([self.devices[n].kind for n in numbers], [self.devices[n].id for n in numbers], middles,
                          np.array([self._early[n] for n in numbers]), self._desk.get("width", 0.) or 1200., self._desk.get("height", 0.) or 600.)

    def _show(self, now, tempo):
        """Give each layer with a picture what the lights show of it at this moment."""
        if self._lying is None:
            boxes = self._boxes()
            self._lying = {slot: pictures.Lying(picture, {**self._desk, **said} if "width" not in said else said, boxes, len(self._index))
                           for slot, (_, said) in self._pictures.items() if (picture := pictures.load(said.get("file", pictures.SAMPLE)))}
        step, self._moment = min(max(now - (self._moment if self._moment is not None else now), 0.), 3600.) * tempo, now
        for slot, (name, _) in self._pictures.items():
            lying, played = self._lying.get(slot), self._played.setdefault(name, [0., 0.])
            if lying:  # its own time goes on from where it is, whatever is changed meanwhile
                played[0], played[1] = played[0] + step, played[1] + step / lying.said["seconds"]
                colors = lying.at(*played)
            self._lib.v4e_picture(self._engine, slot, colors.ctypes.data_as(POINTER(c_float)) if lying else None, len(self._index))

    def _watch(self, now):
        """Give each layer that follows the screen what its lights show of it now."""
        for slot, said in self._screens.items():
            one = self._watching.get(slot) or self._watching.setdefault(slot, Watching(self, said))
            colors = one.colors(self._seen, self._stands, now)
            self._lib.v4e_picture(self._engine, slot, None if colors is None else colors.ctypes.data_as(POINTER(c_float)), len(self._index))

    def _boxes(self):
        """The area of each light, as pictures.Lying wants them. A node of the mesh, and a light that shows one, has that of a key there, however wide the mesh is."""
        found, light = [], 0
        for kind, alone, lights in self._areas:
            size = 0 if alone else pictures.KEY if kind == "node" else pictures.grain([points[0] for points in lights] if len(lights) > 1 else [point for points in lights for point in points])
            for points in lights:
                if alone:
                    width, height, place = alone
                    found.append((light, place.x, place.y, max(width, 1.), max(height, 1.), place.angle, 0))
                else:
                    found += [(light, *point, size, size, 0., kind == "strip") for point in points]
                light += 1
        return found

    def _lights(self, part):
        """The numbers of the lights that {"device": ..., "keys" or "group" or "cells": ...} means."""
        device, kind = part.get("device"), scene.KINDS.get(part.get("group"))
        if kind:
            some = {d.id for d in self.devices if d.kind == kind and device in (None, d.id.removesuffix(scene.ONE))}
            return [i for (name, *_), i in self._index.items() if name in some]
        ours = [name for name in self._ours if device in (None, name)]
        if "keys" in part:
            return [self._index[(name, *NAMES[key])] for name in ours for key in part["keys"] if key in NAMES]
        if "group" in part:
            return [self._index[(name, *cell)] for name in ours for cell in GROUPS.get(part["group"], ())]
        cells = None if "cells" not in part else {tuple(cell) for cell in part["cells"]}
        return [i for (name, *cell), i in self._index.items() if device in (None, name.removesuffix(scene.ONE))
                and (cells is None or tuple(cell) in cells or device and name.endswith(scene.ONE))]

    def reached(self, layer):
        """[((device id, row, column), number of the light)] of all lights that a layer is on."""
        on = {light for part in layer["lights"] for light in self._lights(part)} if "lights" in layer else set(self._index.values())
        return [(where, light) for where, light in self._index.items() if light in on]

    def reaches(self, layer, device):
        """Whether a layer shows on any light of this device."""
        ours = {i for (name, *_), i in self._index.items() if name == device}
        return "lights" not in layer or any(light in ours for part in layer["lights"] for light in self._lights(part))

    @property
    def calming(self):
        """Whether the last frame was smoothed because it flashed too fast to be safe."""
        return bool(self._lib.v4e_calming(self._engine))


@functools.lru_cache(maxsize=1)
def _shown():
    """[(number in a look's values, name), ...] of what Watching() is told."""
    names = [p.name.decode() for p in _parameters()]
    return [(names.index(name), name) for name in ("shows", "depth", "smooth", "vivid", "glow", "ease", "light")]


LIGHT = pictures.linear(np.arange(256) / 255).astype(np.float32)  # of each value of a byte


def cells(monitor, picture):
    """The mean light of each square of ambient.SIDE pixels of a system.screen.Seen's picture: (rows, columns, 3) from the top left, red green blue, linear."""
    columns, rows = monitor.grid
    out = np.empty((-(-rows // ambient.SIDE), -(-columns // ambient.SIDE), 3), np.float32)
    if len(picture) != 4 * columns * rows or library().v4e_cells(picture, columns, rows, ambient.SIDE, LIGHT.ctypes.data, out.ctypes.data):
        raise EngineError("The picture of the screen has another size than it says")
    return out


class Watching:
    """What the lights of an engine show of the screens, for one layer. The table of core/ambient.py is worked out anew when a light, a monitor or a black
    bar moved, and a picture that is the same as the last one is not looked at again."""
    def __init__(self, engine, said):
        self.shows, self.depth, smooth, self.vivid, self.glow, ease, self.light = said
        self.lights = [(device, engine.points[device.id]) for device in engine.devices]
        self.calm, self.count = ambient.Calm(max(smooth, ambient.LEVEL) if self.light > .5 else smooth, ease), sum(len(points) for _, points in self.lights)
        self.seen = self.where = self.wanted = None
        self.parts, self.bars = [], {}  # parts: [(number of the monitor, the numbers of its lights, Table)]

    def colors(self, seen, stands, now):
        """(lights, 4) for v4e_picture(), or None where nothing is seen."""
        if not seen or not seen.monitors:
            self.seen = None
            return None
        if seen is not self.seen or any(bars.new != bars.now for bars in self.bars.values()):
            self.seen, self.wanted = seen, self.look(seen, stands(seen.monitors, int(self.shows)), now)
        if self.wanted is None:
            return None
        light = self.calm.step(self.wanted, now)
        if self.light > .5:  # only now, or the grain of a dark film would get brighter before it is smoothed
            light = self.tinted(light)
        return np.concatenate([pictures.encoded(light), np.ones((self.count, 1))], axis=1).astype(np.float32)

    def look(self, seen, placed, now):
        if not placed:
            return None
        shown = {n: cells(seen.monitors[n], seen.pictures[n]) for _, n in placed}
        inside = {n: self.bars.setdefault(n, ambient.Bars()).look(one, now) for n, one in shown.items()}
        if (placed, inside) != self.where:
            self.where, self.parts = (placed, inside), self.arrange(placed, {n: (one.shape[1], one.shape[0]) for n, one in shown.items()}, inside)
        light = np.zeros((self.count, 3), np.float32)
        for n, numbers, table in self.parts:
            light[numbers] = table.of(shown[n])
        return light if self.light > .5 else self.tinted(light)

    def tinted(self, light):
        light = light.copy()
        for _, numbers, table in self.parts:
            light[numbers] = ambient.tinted(light[numbers], self.vivid, table.back, self.glow, self.light)
        return light

    def arrange(self, placed, grids, inside):
        stands, first, lights = [stand for stand, _ in placed], 0, {}
        for device, points in self.lights:
            for i, light in enumerate(points):
                id = device.id.removesuffix(scene.ONE)
                lights.setdefault(ambient.nearest(stands, light, id), []).append((first + i, light, stands[0].wall_of(id, light)))
            first += len(points)
        return [(placed[k][1], [number for number, *_ in some], Weighed(stands[k], [light for _, light, _ in some], self.depth, *grids[placed[k][1]], inside[placed[k][1]], [wall for *_, wall in some]))
                for k, some in lights.items()]


class Weighed(ambient.Table):
    def of(self, seen):
        """The light of each of its lights, (lights, 3), from what cells() gave."""
        out = np.empty((len(self.first) - 1, 3), np.float32)
        library().v4e_weigh(seen.ctypes.data, seen.shape[0] * seen.shape[1], self.first.ctypes.data, self.cell.ctypes.data, self.weight.ctypes.data, len(out), out.ctypes.data)
        return out


def front(layer, tempo=1., far=False):
    """The core.waves.Front that a press starts in this layer, or None if it starts nothing that travels. `far`: whether a light
    is anywhere but on the desk, which "room" lets the wave go on to."""
    pattern = patterns().get(layer["pattern"])

    def value(name):
        p = pattern.parameters[name]
        return min(max(_number(layer.get(name), p.default), p.low), p.high)
    if not pattern or pattern.name not in ("water", "drop", "ripple", "shockwave"):
        return None
    if pattern.name == "water":
        return Front(value("speed") * tempo, None)
    scale, on = value("scale"), far and value("room") > 0
    speed = tempo * (scale / value("seconds") if pattern.name == "drop" else value("speed"))
    return Front(speed, None if on else scale, pattern.name == "shockwave" and not on)


def tile(columns=32, rows=12, width=1400, height=525):
    """A device for small live pictures of looks: Engine([tile()], layers=...).render(look, now)["tile"] is an
    image, rows x columns x 3 bytes, of a part of a desk this large in mm. Named keys do not exist on it."""
    return scene.Device("tile", "Tile", "other", width, height, rows, columns, tuple(
        scene.Led(r, c, (((c + .5) * width / columns, (r + .5) * height / rows),)) for r in range(rows) for c in range(columns)))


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
