"""What the service needs for the key tester page: the LED test, and presses made on screen."""
import math

from ..core import layout, scene

LEASE = 1  # seconds the LED test goes on without word from the window
WALK = .2  # seconds per LED in the one-by-one test
RUN = .3  # seconds per LED while asking about unknown ones; a single one blinks at this pace
LEDS = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255), "white": (255, 255, 255), "walk": None, "lights": None}

_KEYS = [key[1:3] for key in sorted(layout.KEYS, key=lambda key: (key[1], key[3]))]  # row by row, left to right


def testing(request, now):
    """True while the window asks for an LED test. A window that closed or crashed stops asking."""
    try:
        return (request["show"] in LEDS and 0 <= now - request["stamp"] < LEASE and 0 <= now - request["start"] < 1e6
                and (request["show"] != "lights" or isinstance(request["lights"], list)))
    except (TypeError, KeyError):
        return False  # nothing there, or damaged


def led_frame(request, now, rows, columns):
    """The keyboard grid and the mousepad color for a request that is testing()."""
    color, black = LEDS[request["show"]], (0, 0, 0)
    if color:
        return [[color] * columns] * rows, color
    white, seconds = LEDS["white"], now - request["start"]
    if request["show"] == "lights":  # these, then none: that tells them from lights that are always on
        order = [*request["lights"], "none"]
        on = order[int(seconds / RUN) % len(order)]
    else:
        others = [(r, c) for r in range(rows) for c in range(columns) if (r, c) not in _KEYS]
        order = [*_KEYS, *others, None]  # None is the mousepad
        on = order[int(seconds / WALK) % len(order)]
    return [[white if on in ((r, c), [r, c]) else black for c in range(columns)] for r in range(rows)], black if on else white


def nearest_key(point, place=scene.DESK[scene.BLACKWIDOW_V4.id]):
    """The key closest to a desk point, for effects that only know keys."""
    led, _ = min(scene.on_desk(scene.BLACKWIDOW_V4, place), key=lambda pair: math.dist(pair[1][0], point))
    return led.row, led.column
