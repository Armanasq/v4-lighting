"""Colors and the font, in one place."""
import sys

from ..core.color import rgb

BG, SIDE, CARD, RAISED, LINE = "#0f1217", "#151920", "#1a1f28", "#262d39", "#384152"
TEXT, MUTED, ACCENT, WARN, DARK = "#eef2f8", "#9aa6b8", "#5ee6a8", "#ffc46b", "#0f1217"
UNLIT = "#232a35"
FONT = "Segoe UI" if sys.platform == "win32" else "Ubuntu"


def hexa(value):
    return f"#{value:06x}"


def ink(value):
    """Black or white, whichever reads better on this color."""
    r, g, b = rgb(value)
    return DARK if r * 299 + g * 587 + b * 114 > 125000 else "#ffffff"
