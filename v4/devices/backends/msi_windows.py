"""MSI M99 Pro lighting reports used by MSI Center on Windows.

The mouse stores what it is sent, and calls itself by names that others share. So it gets nothing until the user switches it on, but on a
computer where V4 Lighting has lit it already. Before the first color it is asked what it shows, with the questions of native/holtek_mouse.h,
and switching it off gives that effect back. The table of colors, which the reports overwrite, can't be asked for.

It can't be asked often enough to see another program's change, so what went out is trusted only for this run: it is sent again after a
start, after it was plugged in again and when the user chooses (again()), all within the limits for changes.
"""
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
BEFORE = "m99-windows-before.json"  # {"effect": what it showed before our colors, "ours": whether it shows ours since}
WRITES, YEAR = "m99-windows-writes.json", "m99-windows-year.json"  # when it was changed, for the limits
RELEASE, CALLS_ITSELF = 0x0306, ("E-Signal", "USB Gaming Mouse")  # as the real one was read, docs/MSI_M99_CAPTURE.md
FULL = "The mouse has reached its yearly lighting-write limit"
KEY, ADD = b"FB1464", bytes.fromhex("25f6e4764754e676")  # how the mouse scrambles a feature report
VERSION, GET_EFFECT, SET_EFFECT = 0x80, 0x8D, 0x0D
_sent = None  # the path that this run has sent its setting to
_later = 0.  # when to try again to give the old effect back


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
            if entry["interface_number"] == 2 and entry.get("release_number") == RELEASE
            and (entry.get("manufacturer_string"), entry.get("product_string")) == CALLS_ITSELF]


def scrambled(command, values=(0, 0, 0)):
    """The feature report for one command, with its sum, as the mouse reads it."""
    p = [command, *values, 0, 0, 0, 0xFF - command - sum(values) & 255]
    q = [p[5], p[4] ^ KEY[0], p[7] ^ KEY[1], p[6] ^ KEY[2], p[1] ^ KEY[3], p[0] ^ KEY[4], p[3] ^ KEY[5], p[2]]
    return bytes([0, *((q[i] << 3 | q[(i + 1) % 8] >> 5) + ADD[i] & 255 for i in range(8))])


def unscrambled(wire):
    t = [(byte - add) & 255 for byte, add in zip(wire, ADD)]
    q = [(t[i] >> 3 | t[(i + 7) % 8] << 5) & 255 for i in range(8)]
    return bytes((q[5] ^ KEY[4], q[4] ^ KEY[3], q[7], q[6] ^ KEY[5], q[1] ^ KEY[0], q[0], q[3] ^ KEY[2], q[2] ^ KEY[1]))


def allowed(effect, first, second):
    """Whether these are values that the makers' own programs send, as holtek_mouse.h has them."""
    if effect in (1, 5, 8, 11):
        return second <= 2
    if effect in (2, 6, 7):
        return first <= 4 and second <= 2
    if effect in (3, 4):
        return first <= 4
    if effect == 9:
        return second & 15 <= 2 and second >> 4 <= 4
    if effect == 10:
        return second <= 4
    return effect == 0 and not first and not second


def _ask(mouse, question):
    """The 3 bytes of the answer. Asked twice, and believed only if both agree."""
    answers = []
    for _ in range(2):
        if mouse.send_feature_report(scrambled(question)) != 9:
            raise OSError("short mouse question")
        time.sleep(.02)
        wire = bytes(mouse.get_feature_report(0, 9))
        if len(wire) != 9:
            raise OSError("short mouse answer")
        answers.append(unscrambled(wire[1:]))
    if answers[0] != answers[1] or answers[0][0] != question:
        raise OSError("no clear answer from the mouse")
    return answers[0][1:4]


def _effect_of(mouse):
    """What it shows: the effect and its two values. Only a mouse that says it is the one that was read is asked."""
    if _ask(mouse, VERSION) != bytes((RELEASE >> 8, RELEASE & 255, 0)):
        raise OSError("another mouse than the one that is known")
    effect = _ask(mouse, GET_EFFECT)
    if not allowed(*effect):
        raise OSError("unknown effect")
    return effect


def used():
    """Whether V4 Lighting has lit this computer's mouse already."""
    return any(secrets.stamp(name) is not None for name in (CACHE, WRITES, YEAR))


def _keep_before(mouse):
    """Before our first color, ask what it shows, to give that back. Only while what it shows is surely not ours."""
    before = secrets.read(BEFORE)
    if before.get("ours") or not before and used():
        return
    try:
        effect = _effect_of(mouse).hex()
    except (OSError, ValueError) as error:
        logging.info("MSI M99 Pro mouse: what it showed before can't be read (%s)", error)
        effect = ""
    secrets.write(BEFORE, {"version": 1, "effect": effect, "ours": True})


def _give_back(why):
    """Switched off: the effect of before our first color. It is a change like any other and counts, but may take the last one of a day."""
    global _later
    before = secrets.read(BEFORE)
    try:
        effect = bytes.fromhex(before.get("effect") or "")  # anyone may have edited the file
        paths = mouse_paths() if before.get("ours") and len(effect) == 3 and allowed(*effect) else []
    except (ImportError, OSError, TypeError, ValueError):
        return
    if not paths or time.monotonic() < _later:
        return
    import hid  # there: the paths came from it
    if len(wear.changes(WRITES)) >= wear.MOST or len(wear.changes(YEAR, period=365 * wear.DAY)) >= 1000:
        why[ID] = NotReady("The mouse gets its old lighting back later: it is at its limit for changes")
        return
    try:
        with contextlib.closing(hid.device()) as mouse:
            mouse.open_path(paths[0])
            _effect_of(mouse)  # it answers, and is the mouse that is known
            wear.changes(WRITES, 1)
            wear.changes(YEAR, 1, period=365 * wear.DAY)
            if mouse.send_feature_report(scrambled(SET_EFFECT, effect)) != 9:
                raise OSError("short mouse lighting report")
            time.sleep(.02)
            if _effect_of(mouse) != effect:
                raise OSError("it did not take it")
    except (OSError, ValueError) as error:
        _later = time.monotonic() + AFTER_FAILURE
        why[ID] = NotReady(f"The mouse did not take its old lighting back ({error})")
        return
    secrets.write(BEFORE, {**before, "ours": False})
    logging.info("MSI M99 Pro mouse: its effect of before is back")


class WindowsMouse(Light):
    fps, one_color, keeps = 2, True, True
    feed = "maker"
    device = shapes.matrix(ID, "MSI M99 Pro mouse", "mouse", 1, 1)
    effects = {name: (len(MOUSE[report]) > 1, name != "off") for name, report in REPORT_EFFECTS.items() if name != "off"}
    state = None

    def __init__(self, path, options):
        self.path = path
        self.tune(options)
        self.guard = wear.Still(WRITES, wait=STILL, pause=AGAIN)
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

    def again(self):
        """The user chose anew: send it even if it went last, as another program may have changed the mouse since."""
        global _sent
        _sent = None

    def draw(self, frame):
        global _sent
        import hid

        now = time.monotonic()
        if now >= self.check:
            self.check = now + 5
            if self.path not in mouse_paths():
                _sent = None
                raise OSError("The M99 Pro was disconnected")
        name, colors, speed, brightness = self.target(frame)
        reports = mouse_reports(name, colors, (9, 8, 4, 2, 1)[speed], brightness)
        wanted = [report.hex() for _, report in reports]
        self.guard.wants(wanted)
        path = self.path.hex()
        same = self.last.get("path") == path and self.last.get("reports") == wanted
        if same and _sent == path:
            self.state = None
            return False
        if now < self.retry:
            return False
        self.state = self.guard.waits()
        if not self.state and len(wear.changes(YEAR, period=365 * wear.DAY)) >= 1000:
            self.state = FULL
        if self.state:
            if same:  # on record it shows this already, so there is nothing to tell
                self.state = None
            return False
        try:
            with contextlib.closing(hid.device()) as mouse:
                mouse.open_path(self.path)
                _keep_before(mouse)
                self.guard.goes()
                wear.changes(YEAR, 1, period=365 * wear.DAY)
                for kind, report in reports:
                    send = mouse.send_feature_report if kind == "feature" else mouse.write
                    if send(report) != len(report):
                        raise OSError("short mouse lighting report")
                    time.sleep(.03)
        except OSError as error:
            self.last, _sent = {}, None
            self.retry = now + AFTER_FAILURE
            self.state = f"The M99 Pro did not accept the setting ({error})"
            return False
        self.last, _sent = {"version": 1, "path": path, "reports": wanted}, path
        secrets.write(CACHE, self.last)
        logging.info("MSI M99 Pro mouse: HID accepted %s", name)
        self.state = None

    def release(self):
        # The mouse keeps the last setting. Releasing it must not spend a flash write.
        pass


def find(known, options):
    """"lights": {"msi_mouse": {"on": true}} switches it on. false gives its old effect back and leaves it alone."""
    global _sent
    on, why = options.get("on"), options.get("why", {})
    if on is False:
        _sent = None
        if secrets.read(CACHE).get("reports"):
            secrets.write(CACHE, {"version": 1})
        if ID not in known:  # nothing draws on it any more
            _give_back(why)
        return []
    if ID in known:
        return []
    try:
        paths = mouse_paths()
    except ImportError as error:
        raise NotReady("Install the Windows requirements to control the M99 Pro mouse") from error
    if not paths:
        _sent = None  # plugged in again, it gets the setting again
        return []
    if on is not True and not used():
        why[ID] = NotReady("Off until you switch it on: V4 Lighting would replace the lighting that the mouse has stored")
        return []
    return [WindowsMouse(paths[0], options)]
