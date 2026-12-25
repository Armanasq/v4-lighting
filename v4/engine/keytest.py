"""The light test on the page of a keyboard, as the service shows it: every light in one color, until the window says otherwise."""
from ..core.color import rgb

LEASE = 1  # seconds that it goes on without word from the window
COLORS = {"red": 0xFF0000, "green": 0x00FF00, "blue": 0x0000FF, "white": 0xFFFFFF}


def testing(request, now):
    """True while the window asks for it. A window that closed or crashed stops asking."""
    try:
        return request["show"] in COLORS and 0 <= now - request["stamp"] < LEASE
    except (TypeError, KeyError):
        return False  # nothing there, or damaged


def frame(request, device):
    return bytes(rgb(COLORS[request["show"]])) * (device.rows * device.columns)
