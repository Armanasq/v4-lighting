"""The LED test of the key tester page, as the service shows it."""
from ..core import scene

LEASE = 1  # seconds the LED test goes on without word from the window
WALK = .2  # seconds per LED in the one-by-one test
RUN = .3  # seconds per LED while asking which way a row of them runs
LEDS = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255), "white": (255, 255, 255), "walk": None, "lights": None}

_LIGHTS = sorted((led.row, led.column) for led in scene.BLACKWIDOW_V4.leds)  # keys row by row, then the light bars


def testing(request, now):
    """True while the window asks for an LED test. A window that closed or crashed stops asking."""
    try:
        return (request["show"] in LEDS and 0 <= now - request["stamp"] < LEASE and 0 <= now - request["start"] < 1e6
                and (request["show"] != "lights" or isinstance(request["lights"], list)))
    except (TypeError, KeyError):
        return False  # nothing there, or damaged


RAZER_GRIDS = (8, 23), (6, 22)  # frames in which every key has the row and column of core/layout.py


def spread(device, grid, pad):
    """The frame of one device from the keyboard grid and one color for everything else."""
    if device.kind != "keyboard":
        return bytes(pad) * (device.rows * device.columns)
    if (device.rows, device.columns) in RAZER_GRIDS:
        return b"".join(bytes(color) for row in grid[:device.rows] for color in row[:device.columns])
    frame = bytearray(device.rows * device.columns * 3)
    for led in device.leds:  # the color at the same place of a Razer keyboard
        x, y = led.points[0]
        at = 3 * (led.row * device.columns + led.column)
        frame[at:at + 3] = bytes(grid[min(5, int(6 * y / device.height))][min(21, int(22 * x / device.width))])
    return bytes(frame)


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
        order = [*((r, c) for r, c in _LIGHTS if r < rows and c < columns), None]  # None is the mousepad
        on = order[int(seconds / WALK) % len(order)]
    return [[white if on in ((r, c), [r, c]) else black for c in range(columns)] for r in range(rows)], black if on else white
