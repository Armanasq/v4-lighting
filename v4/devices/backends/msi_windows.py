"""MSI M99 Pro lighting reports used by MSI Center on Windows."""
import contextlib
import logging
import time

from ...core import secrets
from .. import shapes, wear
from ..base import Light, NotReady
from .msi_mouse import AGAIN, AFTER_FAILURE, EFFECTS, STILL, _within, near

REPORT_EFFECTS = dict(off="off", steady="standard", ripple="breathing", lightning="cyclic",
                      neon="neon", wave="wave", reaction="reaction", trail="trailing",
                      drag="slide", **{"yo-yo": "yoyo", "marbles": "marbles", "stars": "star"})
ID = "04d9:a31c"
CACHE = "m99-windows-effect.json"


def _speeds(*rows):
    return [bytes.fromhex(x) for x in rows]

MOUSE = {
    'off':       _speeds('00272b65ffe82d8676'),
    'standard':  _speeds('00272b75fff02d9d6e'),
    'breathing': _speeds('00272b45fff82d9676', '00272b5dfff82d967e', '00272b55fff82d9686', '00272b2dfff82d968e', '00272b25fff82d9696'),
    'neon':      _speeds('00272b75ff00323e76', '00272b4dff00323e7e', '00272b45ff00323e86', '00272b5dff00323e8e', '00272b55ff00323e96'),
    'wave':      _speeds('00272b4dffc8323e76', '00272b45ffc8323e7e', '00272b5dffc8323e86', '00272b55ffc8323e8e', '00272b2dffc8323e96'),
    'reaction':  _speeds('00272b55ffd02d9d6e'),
    'trailing':  _speeds('00272b05ffd82d9696', '00272b0dffd82d968e', '00272b35ffd82d9686', '00272b3dffd82d967e', '00272b25ffd82d9676'),
    'cyclic':    _speeds('00272b1dffe02d9696', '00272b05ffe02d968e', '00272b0dffe02d9686', '00272b35ffe02d967e', '00272b3dffe02d9676'),
    'slide':     _speeds('00272b25ff282d956e'),
    'yoyo':      _speeds('00272d35ff302f9d6e', '00272db5ff302c1d6e', '00272a35ff302c9d6e', '00272ab5ff302d1d6e', '00272b35ff302d9d6e'),
    'marbles':   _speeds('00272b1dff382d6d6e', '00272b05ff382da56e', '00272b0dff382d9d6e', '00272b35ff382d956e', '00272b3dff382d8d6e'),
    'star':      _speeds('00272b05ff402d9d6e'),
}

MOUSE_COLORS = bytes.fromhex('00272a8dffe8858636')

MOUSE_APPLY = bytes.fromhex('00272c6d02384abcd6')

def mouse_reports(style, colors, seconds=2.0, brightness=100):
    """The four reports for one change, as (kind, bytes)."""
    options = MOUSE[style]
    speed = 0 if len(options) == 1 else sum(seconds <= x for x in (8, 4, 2, 1))
    slots = bytearray(33)
    for i in range(8):
        color = colors[i % len(colors)]
        slots[1+i*3:4+i*3] = bytes(((color >> s) & 255)*brightness//100 for s in (16, 8, 0))
    return [('feature', options[speed]), ('feature', MOUSE_COLORS), ('output', bytes(slots)), ('feature', MOUSE_APPLY)]
def mouse_paths():
    import hid

    return [entry["path"] for entry in hid.enumerate(0x04D9, 0xA31C)
            if entry["interface_number"] == 2]


class WindowsMouse(Light):
    fps, one_color, keeps = 2, True, True
    feed = "maker"
    device = shapes.matrix(ID, "MSI M99 Pro mouse", "mouse", 1, 1)
    effects = {name: (len(MOUSE[report]) > 1, name != "off") for name, report in REPORT_EFFECTS.items() if name != "off"}
    state = None

    def __init__(self, path, options):
        self.path = path
        self.tune(options)
        self.guard = wear.Still("m99-windows-writes.json", wait=STILL, pause=AGAIN)
        self.last = secrets.read(CACHE)
        self.retry = 0.
        self.check = 0.

    @property
    def effect(self):
        reports = self.last.get("reports") or ()
        if not reports:
            return ""
        first = reports[0]
        return next((name for name, options in MOUSE.items()
                     if name not in ("off", "standard") and any(report.hex() == first for report in options)), "")

    def tune(self, options):
        choice = options.get("effect")
        self.choice = choice if isinstance(choice, str) and choice in EFFECTS else None
        self.speed = _within(options.get("speed"), 0, 4, 3)
        self.brightness = _within(options.get("brightness"), 0, 100, 100)
        color = options.get("color")
        self.color = color if type(color) is int and 0 <= color <= 0xFFFFFF else None

    def target(self, frame):
        name, speed = self.choice, self.speed
        color = self.color if self.color is not None else int.from_bytes(frame, "big")
        colors = [color]
        suggest = None
        if not any(frame) and self.color is None:
            name = "off"
        elif name is None:
            hint = self.look.get("mouse_effect") if self.look else None
            suggest = (hint, self.speed) if hint in EFFECTS else near(self.look) if self.look and self.look["colors"] else None
            name, speed = suggest or ("steady", self.speed)
            if suggest and self.color is None:
                colors = self.look.get("mouse_colors") or self.look["colors"]
                if len(colors) > 8:
                    colors = [colors[i * len(colors) // 8] for i in range(8)]
        brightness = self.brightness
        if suggest and self.look and self.look["level"] < 1:
            brightness = round(brightness * self.look["level"])
        return REPORT_EFFECTS[name], colors, speed, brightness

    def draw(self, frame):
        import hid

        now = time.monotonic()
        if now >= self.check:
            self.check = now + 5
            if self.path not in mouse_paths():
                raise OSError("The M99 Pro was disconnected")
        name, colors, speed, brightness = self.target(frame)
        reports = mouse_reports(name, colors, (9, 8, 4, 2, 1)[speed], brightness)
        wanted = [report.hex() for _, report in reports]
        self.guard.wants(wanted)
        path = self.path.hex()
        if self.last.get("path") == path and self.last.get("reports") == wanted:
            self.state = None
            return False
        if now < self.retry:
            return False
        self.state = self.guard.waits()
        if not self.state and len(wear.changes("m99-windows-year.json", period=365 * wear.DAY)) >= 1000:
            self.state = "The mouse has reached its yearly lighting-write limit"
        if self.state:
            return False
        try:
            with contextlib.closing(hid.device()) as mouse:
                mouse.open_path(self.path)
                self.guard.goes()
                wear.changes("m99-windows-year.json", 1, period=365 * wear.DAY)
                for kind, report in reports:
                    send = mouse.send_feature_report if kind == "feature" else mouse.write
                    if send(report) != len(report):
                        raise OSError("short mouse lighting report")
                    time.sleep(.03)
        except OSError as error:
            self.last = {}
            self.retry = now + AFTER_FAILURE
            self.state = f"The M99 Pro did not accept the setting ({error})"
            return False
        self.last = {"version": 1, "path": path, "reports": wanted}
        secrets.write(CACHE, self.last)
        logging.info("MSI M99 Pro mouse: HID accepted %s", name)
        self.state = None

    def release(self):
        # The mouse keeps the last setting. Releasing it must not spend a flash write.
        pass


def find(known, options):
    if options.get("on") is False:
        if secrets.read(CACHE).get("reports"):
            secrets.write(CACHE, {"version": 1})
        return []
    if ID in known:
        return []
    try:
        paths = mouse_paths()
    except ImportError as error:
        raise NotReady("Install the Windows requirements to control the M99 Pro mouse") from error
    return [WindowsMouse(paths[0], options)] if paths else []
