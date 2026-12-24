"""What all lights on the network share: coming and going, rate limits, flash limit, test and geometry.

A family says in open(), show(), check() and restore() how to talk to its lights; everything about when
is decided here. A light that is off costs one attempt per half minute, on its own thread.
"""
import hashlib
import json
import logging
import time
from collections import deque
from dataclasses import replace

from ...core import ipc
from ...core.scene import Device, Led, pieces
from .. import base
from . import net

PATIENCE = 2, 30    # seconds between attempts to reach a light, first and longest
LOOK = 15           # seconds between checks that a light is still there
TEST = 4            # seconds a test takes
SETTLED = .5        # seconds that an effect of the light's own must be wanted before it starts, so that a moved slider sends one
FLASHES = 3         # per second at most, see Flashes
SECOND = 1.1        # of the flash limit: the network can bring frames closer together than they were sent
LINEAR = bytes(round(255 * (v / 255 / 12.92 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4)) for v in range(256))  # a color as on a screen, to light


class Flashes:
    """Holds a frame back if the whole light would flash more than three times in a second.

    A flash is a pair of opposing changes, as in WCAG 2.2, guideline 2.3: of relative luminance by 10% of the
    maximum while the darker one is below 80%, or of saturated red by 20/320. A lamp fills the room, so its size
    never excuses it. ponytail: each light counts for itself; a running light on a strip keeps its average and is
    never held, but a flashing part of a large strip is not noticed.
    """
    def __init__(self):
        self.signals = [[None, 0, deque(maxlen=2 * FLASHES), step] for step in (.1, .0625)]

    def allow(self, frame, now):
        light = frame.translate(LINEAR)
        r, g, b = (sum(light[i::3]) * 3 / len(frame) / 255 for i in range(3))
        turns = []
        for signal, value in zip(self.signals, (.2126 * r + .7152 * g + .0722 * b, max(0., r - g - b))):
            extreme, direction, times, step = signal
            change = value - (value if extreme is None else extreme)
            if extreme is None or change * direction > 0:
                turns.append((signal, value, direction))
            elif abs(change) >= step and (step != .1 or min(value, extreme) < .8):
                if len(times) == times.maxlen and now - times[0] < SECOND:
                    return False
                turns.append((signal, value, 1 if change > 0 else -1))
        for signal, value, direction in turns:
            if signal[1] != direction:
                signal[2].append(now)
            signal[0], signal[1] = value, direction
        return True


def place(entry):
    """The Device of an entry, in millimetres. `length` is its width, or the longer side if it has
    points, so the user can correct any size."""
    count, rows, length = entry["count"], entry.get("rows", 1), entry["length"]
    if "points" in entry:
        xs, ys = zip(*entry["points"])
        scale = length / (max(max(xs) - min(xs), max(ys) - min(ys)) or 1)
        points = [((x - min(xs)) * scale, (y - min(ys)) * scale) for x, y in entry["points"]]
        margin = length / 20
        points = [(x + margin, y + margin) for x, y in points]
        width, height = (max(v) + margin for v in zip(*points))
        leds = tuple(Led(0, i, (point,)) for i, point in enumerate(points))
        return Device(entry["id"], entry["name"], "other", width, height, 1, count, leds)
    if "zone" in entry:  # one color for a whole strip, the average along it, or one for each piece
        points = tuple(((i + .5) * length / entry["zone"], 5.) for i in range(entry["zone"]))
        strip = Device(entry["id"], entry["name"], "strip", length, 10., 1, 1, (Led(0, 0, points),))
        return replace(pieces(strip), together=False) if entry.get("pieces") else strip
    columns = count // rows
    pitch = length / columns
    height = pitch * rows if rows > 1 else length if count == 1 else 10.
    leds = tuple(Led(row, column, (((column + .5) * pitch, (row + .5) * height / rows),))
                 for row in range(rows) for column in range(columns))
    return Device(entry["id"], entry["name"], "strip" if rows == 1 < count else "other", length, height, rows, columns, leds)


def request(number):
    """The name of the request file that asks a light to show its test, see core/ipc.py."""
    return "test-" + hashlib.sha256(number.encode()).hexdigest()[:16]


class NetworkLight(base.Light):
    fps = 30        # how often the hub offers a frame; `rate` decides how many are sent
    rate = 10.      # the most frames per second the family allows
    calm = 0        # changes smaller than this in every channel are not sent
    lit = "Lit"     # the state while it is connected
    keep = None     # seconds after which an unchanged frame is sent again, for real-time modes that run out
    repeat = 0      # times an unchanged frame is sent again at once, for protocols that may lose it
    closing = 5     # an SP548E over Bluetooth needed 3.0
    settle = LOOK   # seconds from connecting to the first check
    delay = .02     # seconds between arrival at the light and light, as far as published

    def __init__(self, entry, key=None):
        self.entry, self.key, self.device = entry, key or {}, place(entry)
        self.state, self.gone, self.online, self.began = "Connecting", False, False, time.monotonic()
        self.failed, self.missed, self.retry, self.looked, self.lead = 0, 0, 0., 0., self.delay
        self.flashes, self.sent, self.sent_at, self.again = Flashes(), None, 0., 0
        self.tested, self.request, self.own = None, request(entry["id"]), None
        self.asked, self.since = None, 0.  # the own effect that was wanted last, and since when

    # What a family provides

    def open(self):
        """Connect, take over and return the state to give back at the end, or None if it returns by itself."""

    def show(self, frame):
        """Send one frame."""

    def play(self, own):
        """Show one of the light's own effects, see entry["own"], or change its speed or brightness. No frames come meanwhile."""

    def like(self, look):
        """The own effect that comes near a look, see Player.meant, in the form of entry["own"], or None."""

    def check(self):
        """Raise OSError if the light is not there any more."""

    def ready(self, frame, now):
        """Whether a frame that differs from the last one may go out now. For a light that wears out with every change."""
        return True

    def restore(self, before):
        """Show again what open() found."""

    def shut(self):
        """Close the connections. Must work at any time."""

    # The interface of base.Light

    def draw(self, frame):
        if self.gone:
            raise OSError("removed or changed by the user")
        now = time.monotonic()
        if not self.online and not self.connect(now):
            return
        if ipc.receive(self.request):
            self.tested = now
        if self.tested is not None:
            frame = self.test(now - self.tested) or frame
        try:
            if now - self.looked >= LOOK:
                self.visit(now)
            own = self.wanted(now)
            if own != self.own:
                if own:
                    self.play(own)
                self.own, self.sent = own, None
            if own:
                return
            if frame == self.sent or self.calm and self.sent and any(frame) and max(abs(a - b) for a, b in zip(frame, self.sent)) < self.calm:
                if self.again and now - self.sent_at >= .1:
                    self.again -= 1
                elif not self.keep or now - self.sent_at < self.keep:
                    return
            elif now - self.sent_at < 1 / self.rate or not self.ready(frame, now):
                return
            elif self.flashes.allow(frame, now):
                self.again = self.repeat
            elif self.sent is None or not self.keep or now - self.sent_at < self.keep:
                return
            else:
                frame = self.sent
            self.show(frame)
            self.sent, self.sent_at = frame, now
            self.failed = 0
        except net.Busy:
            self.sent_at = now + 1  # nothing for a second longer than usual
        except net.TROUBLE as error:
            self.lost(error)

    def wanted(self, now):
        """The own effect to show now: the one the user set, or one that comes near the look. None for our frames."""
        look = self.look
        if look is None or self.tested is not None or not look["level"]:
            return None
        own = self.entry.get("own") or (self.like(look) if self.entry.get("near", False) else None)
        own = own and {**own, "brightness": round(own["brightness"] * look["level"])}
        if own != self.asked:
            self.asked, self.since = own, now
        return own if own is None or now - self.since >= SETTLED else self.own

    def visit(self, now):
        """Wi-Fi loses a packet now and then, so only the second miss in a row counts."""
        self.looked = now
        try:
            self.check()
            self.missed = 0
        except OSError:
            self.missed += 1
            if self.missed > 1:
                raise
            self.looked = now - LOOK + 1

    def connect(self, now):
        if now < self.retry:
            return False
        try:
            before = self.open()
            if before is not None:
                self.remember(before)
        except net.TROUBLE as error:
            self.lost(error)
            return False
        self.online, self.state, self.sent, self.missed = True, self.lit, None, 0
        self.looked = time.monotonic() - LOOK + self.settle
        logging.info("%s light: answers after %.1f s", self.entry["family"], time.monotonic() - self.began)
        return True

    def lost(self, error):
        if self.online:
            logging.info("%s light: connection lost", self.entry["family"])
            self.began = time.monotonic()
        self.online, self.sent, self.own = False, None, None
        self.failed += 1
        wait = PATIENCE[1] if isinstance(error, net.Refused) else min(PATIENCE[1], PATIENCE[0] * 2 ** min(self.failed - 1, 9))
        self.retry = time.monotonic() + wait
        state = str(error) if isinstance(error, net.Refused) else "Off or unreachable"
        if state != self.state:
            logging.info("%s light: %s (%s)", self.entry["family"], state, type(error).__name__)
        self.state = state
        self.shut()

    def release(self):
        before = self.recall()
        try:
            if self.online:
                self.restore(before)
                self.forget()
        except (*net.TROUBLE, KeyError, TypeError, AttributeError):  # the last three: a damaged file
            pass  # it is off; the next run gives it back, see remember()
        finally:
            self.online = False
            self.shut()

    def facts(self):
        return {"firmware": self.entry.get("firmware", ""), "serial": self.entry.get("serial", "")}

    def measured(self, seconds):
        """A round trip took this long. Keeps `lead` near what is usual, not at the last outlier."""
        value = seconds / 2 + self.delay
        self.lead = value if self.lead == self.delay else .8 * self.lead + .2 * value

    # Lights without a real-time mode keep our last color if the app is killed. What they showed before is
    # kept in a file until they have it back, so the next run returns it and not our own last color.

    def remember(self, before):
        ipc.RUNTIME.mkdir(mode=0o700, exist_ok=True)
        try:
            with open(ipc.RUNTIME / self.request.replace("test", "before"), "x", encoding="utf-8") as file:
                json.dump(before, file)
        except FileExistsError:
            pass

    def recall(self):
        try:
            return json.loads((ipc.RUNTIME / self.request.replace("test", "before")).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def forget(self):
        (ipc.RUNTIME / self.request.replace("test", "before")).unlink(missing_ok=True)

    def test(self, seconds):
        """Red, green, blue, then white with the first quarter red: that is where the light begins."""
        count = len(self.device.leds)
        size = self.device.rows * self.device.columns
        if seconds >= TEST:
            self.tested = None
            return None
        step = int(seconds)
        if step == 3 and count >= 4:
            return bytes((200, 0, 0)) * (size // 4) + bytes((200, 200, 200)) * (size - size // 4)
        return bytes([(200, 0, 0), (0, 200, 0), (0, 0, 200), (200, 200, 200)][step]) * size


def hsv(rgb):
    """(hue 0-1, saturation 0-1, value 0-1) of three bytes."""
    import colorsys
    return colorsys.rgb_to_hsv(*(v / 255 for v in rgb))
