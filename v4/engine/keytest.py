"""The light test on the page of a keyboard, as the service shows it: all lights of that one in one color, until the window says otherwise."""
from ..core.color import rgb

LEASE = 1  # seconds that it goes on without word from the window
COLORS = {"red": 0xFF0000, "green": 0x00FF00, "blue": 0x0000FF, "white": 0xFFFFFF}


def testing(request, now):
    """True while the window asks for it. A window that closed or crashed stops asking. `now` is when the step of the service began, and the window
    may have asked since then."""
    try:
        return request["show"] in COLORS and isinstance(request["device"], str) and abs(now - request["stamp"]) < LEASE
    except (TypeError, KeyError):
        return False  # nothing there, or damaged


def frame(request, device):
    """At full brightness, whatever the settings say."""
    return bytes(rgb(COLORS[request["show"]])) * (device.rows * device.columns)
