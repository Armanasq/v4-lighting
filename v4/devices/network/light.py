"""What all lights on the network share: coming and going, rate limits, flash limit, test and geometry.

A family says in open(), show(), check() and restore() how to talk to its lights; everything about when
is decided here. A light that is off costs one attempt per half minute, on its own thread.
"""
import hashlib
import json
import logging
import os
import time
from collections import deque
from contextlib import suppress
from dataclasses import dataclass, replace

from ...core import ipc, secrets
from ...core.scene import Device, Led, pieces
from .. import base, power, wear
from ..base import ORDERS, ordered
from ..products import families
from . import net, store

PATIENCE = 2, 30    # seconds between attempts to reach a light, first and longest
LOOK = 15           # seconds between checks that a light is still there
TEST = 4            # seconds a test takes
LAST, LONG = "last", 8  # a test that lights only the last LED, to see whether their number is right, and its seconds
SETTLED = .5        # seconds that an effect of the light's own must be wanted before it starts, so that a moved slider sends one
FLASHES = 3         # per second at most, see Flashes
SECOND = 1.1        # of the flash limit: the network can bring frames closer together than they were sent
TRIES = 7           # times that a color goes out again if nobody knows whether the light has it, each after twice the pause
REST = 3600         # seconds after which a new connection is worth one more
OFF, CHOSEN = "Switched off", "Shows what was chosen in another app"  # the state of a light that is left alone
UNSURE = "Does not say whether it has this color, so it is not sent again. The next color will be"
CLOSED = "Do not keep a bulb at full brightness for hours in a closed lamp, unless it is made for that."  # Philips Hue and Govee say so
STEADY = 60         # seconds that a connection must hold before the pauses begin with the short one again
FRAMES = 8          # the last ones are kept in a file, for a light that was changing when the app was killed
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


def feeds(entry, usual):
    """What feeds a light, see "feed" in base.py. `usual`: that of a family without a file in products/."""
    said = families().get(entry["family"], {}).get("power", usual)
    return "maker" if said == "user" and "zone" not in entry and entry["count"] == 1 else said  # a bulb with the controller of a strip inside


def measured(entry):
    """Whether somebody told the length of a strip. Else it is only assumed, for the drawing."""
    return entry.get("rows", 1) == 1 and any(fact[0] == "Length" for fact in entry.get("facts", ()))


def request(number):
    """The name of the request file that asks a light to show its test, see core/ipc.py."""
    return "test-" + hashlib.sha256(number.encode()).hexdigest()[:16]


def trial(request):
    """What manage.test() has left with a request: an order of colors to try, or LAST. None: the test as it is, in the order that is saved."""
    what = ipc.collect(request + "-what")
    return what if what in (*ORDERS, LAST) else None


@dataclass
class Known:
    """What stays known of a light when its Light is made anew, after a change of its name for example."""
    frame: bytes = None        # sent last, and not given back since
    at: float = float("-inf")  # when that left, on time.monotonic()
    tries: int = 0             # how often it went out again
    on: bool = False           # it was seen to be on, and not in a scene, since we lit it
    left: str = ""             # OFF or CHOSEN: someone else did that, so it is left alone


_known = {}  # id -> Known


def supply(entry, curve=power.PLAIN):
    """What feeds this strip of a user, see power.py."""
    count, guessed = entry["count"], 0
    if "zone" in entry:  # it does not say how many lights it has. ponytail: at 12 and 24 V a guess, and exact only with the watts that its user enters
        # At 5 V each LED takes its 20 mA for each color, however many of them one chip lights. Never fewer than the chips that get colors: the length may be wrong
        count, least = max(entry["zone"], round(entry["length"] * entry.get("density", power.DENSE) / 1000)) if entry.get("volts") == 5 else entry["zone"], entry["zone"]
        guessed = power.DENSE if "density" not in entry and count > least else 0
    return power.Supply(entry if measured(entry) else {key: value for key, value in entry.items() if key != "length"}, count, power.STRIP, curve, guessed)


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
    link = None     # its connection, if that is a bluetooth.Link
    curve = power.PLAIN  # what it makes of a byte before it sends it
    waits = None, 0  # for one that may store each color, see wear.Still
    asks = False    # whether check() comes before each frame, so that one that was switched off elsewhere is not lit again. For slow ones

    def __init__(self, entry, key=None):
        self.entry, self.key, self.device = entry, key or {}, place(entry)
        self.called = f"{entry['family']} {entry['id'][-4:]}"  # in the log: which one of two alike. An id says nothing of the address, see store.ident()
        self.state, self.gone, self.stays, self.online, self.began = "Connecting", False, False, False, time.monotonic()
        self.failed, self.missed, self.retry, self.looked, self.lead = 0, 0, 0., 0., self.delay
        self.flashes, self.sent, self.sent_at, self.again = Flashes(), None, 0., 0
        self.tested, self.request, self.own = None, request(entry["id"]), None
        self.trial = None  # what a test tries, see trial() and arranged()
        self.asked, self.since = None, 0.  # the own effect that was wanted last, and since when
        # A color stays there without us and may be stored each time. So it is only sent with a need, and `rate` counts from when it left.
        self.slow = self.rate <= 1
        family = families().get(entry["family"], {})
        self.keeps, self.fps, self.feed = family.get("keeps", self.keeps), family.get("fps", self.fps), feeds(entry, self.feed)
        self.take(entry)
        self.worn = wear.Still(self._file("changes") + ".json", *self.waits)  # not `still`, as draw() has more to do than to send
        self.told, self.reached, self.after, self.mine = "", None, False, False  # why it waits; what it showed when it was reached; after a test; whether it shows a color of the look
        self.careful()
        self.known, self.kept, self.count = _known.setdefault(entry["id"], Known()), False, 0
        if self.known.at < 0:  # another process may have had it
            with suppress(OSError):
                self.known.at = time.monotonic() - max(0., time.time() - self._mark().stat().st_mtime)

    def take(self, entry):
        """Its entry, with another effect or other answers about what feeds it. All else in it needs a new Light."""
        self.entry = entry
        self.supply = supply(entry, self.curve) if self.feed == "user" else None

    # What a family provides

    def open(self):
        """Connect, take over and return the state to give back at the end, or None if it returns by itself. While the light is
        left alone nobody calls show(), so what changes the light belongs there."""

    def show(self, frame):
        """Send one frame."""

    def leaves(self):
        """The time until the next frame counts from here. For a show() that waits for a confirmation after its last message."""
        self.known.at = time.monotonic()

    def play(self, own):
        """Show one of the light's own effects, see entry["own"], or change its speed or brightness. No frames come meanwhile."""

    def like(self, look):
        """The own effect that comes near a look, see Player.meant, in the form of entry["own"], or None."""

    def check(self):
        """Raise OSError if the light is not there any more. May return what it shows, in the form of open(), for away()."""

    def away(self, state):
        """OFF or CHOSEN if this state, from open() or check(), is not from a frame of ours, but someone else switched it off or
        chose a scene. "" if it shows some color, or for a light that can't tell. See heed()."""
        return ""

    def shows(self, state, frame):
        """Whether this state is what the light tells while it shows this frame. None if that can't be said."""

    def restore(self, before):
        """Show again what open() found. False if nothing was sent for that."""
        return False

    def shut(self):
        """Close the connections. Must work at any time."""

    def arranged(self, frame):
        """The frame as its controller needs it to show these colors. All else here, also what is written down, has the colors as they are meant."""
        order = self.trial if self.tested is not None and self.trial in ORDERS else self.entry.get("order")
        return ordered(frame, order) if order and isinstance(frame, bytes) else frame

    # The interface of base.Light

    def draw(self, frame):
        if self.gone:
            # Only its name or length is new: the next Light goes on with this one's color, as after a kill. Its own light in between would be
            # one change more for a lamp that wears out, and for minutes what the user sees
            self.stays = (self.slow or self.one_color) and self.kept and _known.get(self.entry["id"]) is self.known
            raise OSError("removed or changed by the user")
        now, known = time.monotonic(), self.known
        self.worn.wants((frame, self.entry.get("own")))
        if not self.online and not self.connect(now):
            return
        if ipc.receive(self.request):
            self.tested, self.trial = now, trial(self.request)
        if self.tested is not None:
            if known.left:  # but now its user wants to see it: from the start, as it may show something new
                known.left, known.on, self.online = "", False, False
                self.shut()
                if not self.connect(now):
                    return
            test = self.test(max(0., now - self.tested))
            frame = self.dimmed(test) if test else frame
        try:
            if now - self.looked >= LOOK:
                self.visit(now)
            if known.left:
                return
            own = self.wanted(now)
            if own != self.own:
                if own:
                    if self.one_color:
                        self.told = self.worn.waits()
                        self.state = self.told or self.lit
                        if self.told:
                            return
                        self.worn.goes()
                    self.play(own)
                    self.note(json.dumps(own).encode(), True)
                self.own, self.sent = own, None
            if own:
                return
            if frame == self.sent or self.calm and self.sent and any(frame) and max(abs(a - b) for a, b in zip(frame, self.sent)) < self.calm:
                self.after = False
                if self.told:
                    self.state, self.told = self.lit, ""
                if self.again and now - self.sent_at >= .1:
                    self.again -= 1
                elif not self.keep or now - self.sent_at < self.keep:
                    return
            elif not self.slow and now - self.sent_at < 1 / self.rate or self.one_color and not self.ready(frame) or self.slow and not self.due(frame, now):
                return
            elif self.flashes.allow(frame, now):
                self.again = self.repeat
            elif self.sent is None or not self.keep or now - self.sent_at < self.keep:
                return
            else:
                frame = self.sent
            known.tries = known.tries + 1 if frame == known.frame else 0
            known.on = known.on and any(frame)
            known.frame, at = frame, known.at
            self.note(frame)
            if self.one_color:
                if frame != self.sent:
                    self.worn.goes()
                self.mine, self.after = self.mine or self.tested is None, False
            try:
                self.show(self.arranged(frame))
            finally:
                if known.at == at:
                    self.leaves()
            self.sent, self.sent_at = frame, now
            if now - self.up >= STEADY:
                self.failed = 0
            if self.told or self.state == UNSURE:
                self.state, self.told = self.lit, ""
            if self.asks and not known.on:  # see soon that it is lit, to notice when it is not any more
                self.looked = min(self.looked, now - LOOK + 2)
        except net.Busy:
            self.sent_at = now + 1  # nothing for a second longer than usual
            known.at = max(known.at, time.monotonic()) + 1
        except net.TROUBLE as error:
            self.lost(error)

    def ready(self, frame):
        """Whether a light that may store each color can have this one now."""
        if self.sent is None and self.reached is not None and self.shows(self.reached, self.arranged(frame)):  # it shows this already, from before a new start
            self.state, self.told = self.lit, ""
            return False
        if self.after and not any(frame) and not self.mine:  # the dark frames of manage.test()
            self.after = False
            return False
        waited, self.told = self.told, self.worn.used() if self.after or self.tested is not None else self.worn.waits()
        if waited or self.told:
            self.state = self.told or self.lit
        return not self.told

    def due(self, frame, now):
        """Whether a slow light may have this frame now. Waits for the last moment, after asking it, so that none goes to one that is off."""
        known = self.known
        if frame == known.frame and known.tries >= TRIES:
            self.state = UNSURE
            return False
        pause = max(1 / self.rate, 2 ** known.tries if frame == known.frame else 0)
        if time.monotonic() < known.at + pause - .3:
            return False
        if self.asks and time.monotonic() - self.looked > .5:
            self.visit(now)
            if known.left or frame == self.sent:
                return False
        time.sleep(max(0., known.at + pause - time.monotonic()))
        return True

    def wanted(self, now):
        """The own effect to show now: the one the user set, or one that comes near the look. None for our frames."""
        look = self.look
        if look is None or self.tested is not None or not look["level"]:
            return None
        own = self.entry.get("own") or (self.like(look) if self.entry.get("near", False) else None)
        own = own and {**own, "brightness": min(round(own["brightness"] * look["level"]), self.supply.most() if self.supply else 255)}
        if own != self.asked:
            self.asked, self.since = own, now
        return own if own is None or now - self.since >= SETTLED else self.own

    def visit(self, now):
        """Wi-Fi loses a packet now and then, so only the second miss in a row counts."""
        self.looked = now
        try:
            state = self.check()
            self.missed = 0
        except OSError:
            self.missed += 1
            if self.missed > 1:
                raise
            self.looked = now - LOOK + 1
        else:
            if state is not None:
                self.heed(state)

    def heed(self, state, back=False):
        """What someone else did to a light that we had lit stays: it is left alone until it is switched on there again, or here (a new
        start of the lights, or a test). `back`: it has just been reached again. If it is on then, someone may have cut its power and
        switched it on, so it is lit, whatever it shows."""
        known, why = self.known, self.away(state)
        if known.left:
            if known.left == OFF != why or back and not why:
                known.left, known.on, known.frame, self.sent, self.state, self.kept = "", False, None, None, self.lit, False
                self.remember(state)
            else:
                known.left = self.state = why or known.left
        elif known.frame is None:
            return
        elif known.on and why and any(known.frame) and not (back and why == CHOSEN):
            self.leave(why)
        else:
            known.on = not why and any(known.frame)
            if self.slow and self.shows(state, self.arranged(known.frame)):
                self.sent, known.tries = known.frame, 0
                self.state = self.lit if self.state == UNSURE else self.state

    def leave(self, why):
        """Someone else did this to a light that we had lit. heed() finds out from what the light shows; a family that knows more calls it itself."""
        if not self.known.left:
            self.known.left = self.state = why
            self.forget()  # what it shows is what its user wants
            logging.info("%s light: %s", self.called, why)

    def connect(self, now):
        if now < self.retry:
            return False
        try:
            before = self.open()
            self.state, self.sent, self.reached, self.mine = self.known.left or self.lit, None, before, False
            if before is not None:
                if not self.known.left:
                    self.remember(before)
                self.heed(before, True)
        except net.TROUBLE as error:
            self.lost(error)
            return False
        self.online, self.missed, self.up = True, 0, time.monotonic()
        if self.tested is not None:
            self.tested = time.monotonic()  # a slow connection must not eat the time of the test
        if now - self.known.at > REST:
            self.known.tries = min(self.known.tries, TRIES - 1)
        self.looked = time.monotonic() - LOOK + self.settle
        logging.info("%s light: answers after %.1f s", self.called, time.monotonic() - self.began)
        return True

    def lost(self, error):
        if self.link and self.link.overdone():  # better slow than gone. Adding it again forgets this
            logging.info("%s light: its connection stays slow from now on, as it ended after it was made faster", self.called)
            self.entry = {**self.entry, "gentle": True}
            if any(entry["id"] == self.entry["id"] for entry in store.lights()):
                store.put(self.entry)
        if self.online:
            logging.info("%s light: connection lost", self.called)
            self.began = time.monotonic()
        self.online, self.sent, self.own = False, None, None
        self.failed += 1
        wait = error.pause or PATIENCE[1] if isinstance(error, net.Refused) else min(PATIENCE[1], PATIENCE[0] * 2 ** min(self.failed - 1, 9))
        self.retry = time.monotonic() + wait
        state = str(error) if isinstance(error, net.Refused) else "Off or unreachable"
        if state != self.state:
            logging.info("%s light: %s (%s)", self.called, state, type(error).__name__)
        self.state = state
        self.shut()

    def hasten(self):
        """Its user is there and may just have switched it on: try now, and as often as at first."""
        self.failed, self.retry = 0, 0.

    def release(self):
        before, known = self.recall(), self.known
        try:
            if self.online and not known.left and not self.stays:
                if self.slow and known.frame is not None:
                    time.sleep(min(1., max(0., known.at + 1 / self.rate - time.monotonic())))
                sent = True
                try:
                    sent = self.restore(before) is not False
                finally:
                    if self.one_color and sent:
                        self.worn.goes()
                self.forget()
        except (*net.TROUBLE, KeyError, TypeError, AttributeError):  # the last three: a damaged file
            pass  # it is off; the next run gives it back, see remember()
        finally:
            if self.online and self.slow:
                known.at = time.monotonic()
                self._touch()
            if not self.gone:  # the user switched the lights off, so with the next start he wants them lit
                known.left, known.on, known.tries = "", False, 0
            self.online = False
            self.shut()

    def facts(self):
        return {"firmware": self.entry.get("firmware", ""), "serial": self.entry.get("serial", "")}

    def measured(self, seconds):
        """A round trip took this long. Keeps `lead` near what is usual, not at the last outlier."""
        value = seconds / 2 + self.delay
        self.lead = value if self.lead == self.delay else .8 * self.lead + .2 * value

    # Lights without a real-time mode keep our last color if the app is killed. What they showed before is kept in a private file until
    # they have it back, so the next run returns it and not our own last color, also after a reboot. What we sent last is in a second file:
    # if the light shows something else by then, its user has changed it, and that is what it gets back.

    def _file(self, kind):
        return self.request.replace("test", kind)

    def _mark(self):
        """An empty file that ends with the session: when the light was given back, and that this session has a file of what it showed."""
        return ipc.RUNTIME / self._file("left")

    def _touch(self):
        with suppress(OSError):
            ipc.RUNTIME.mkdir(mode=0o700, exist_ok=True)
            self._mark().touch()

    def remember(self, before):
        if self.kept:
            return  # by this run
        name = self._file("before")
        if not ((secrets.folder() / name).exists() and self._ours(before)):
            secrets.write(name, {"before": before})
            (secrets.folder() / self._file("sent")).unlink(missing_ok=True)
            self._touch()
        self.kept = str(secrets.folder() / self._file("sent"))  # where note() writes

    def _ours(self, state):
        """Whether the light still shows what an earlier run sent last."""
        try:
            data = (secrets.folder() / self._file("sent")).read_bytes()
        except OSError:
            return False
        size = self.device.rows * self.device.columns * 3
        sent = [data[at:at + size] for at in range(0, len(data), size)]
        with suppress(ValueError):
            if data.startswith(b'{"'):
                sent = [json.loads(data)]
        said = [self.shows(state, self.arranged(one)) for one in sent]
        return any(said) or None in said and self._mark().exists()

    def note(self, sent, own=False):
        """Write down what is sent: a frame in one of FRAMES places, or an effect of its own. In place and without waiting for the disk, as
        this may be 40 times a second. ponytail: after a power cut the last half minute of a moving picture can be missing."""
        if self.kept:
            self.count = 0 if own else self.count + 1
            with suppress(OSError):
                file = os.open(self.kept, os.O_WRONLY | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o600)
                try:  # without Path and open(), which take three times as long as this
                    if self.count < 2:
                        os.ftruncate(file, 0)
                    os.lseek(file, max(0, self.count - 1) % FRAMES * len(sent), os.SEEK_SET)
                    os.write(file, sent)
                finally:
                    os.close(file)

    def recall(self):
        return secrets.read(self._file("before")).get("before")

    def forget(self):
        self.kept, self.known.frame = False, None
        for kind in "before", "sent":
            (secrets.folder() / self._file(kind)).unlink(missing_ok=True)

    def test(self, seconds):
        """Red, green, blue, then white with the first quarter red: that is where the light begins. Only green where each color may be stored."""
        count = len(self.device.leds)
        size = self.device.rows * self.device.columns
        if self.trial == LAST and count > 1 and seconds < LONG:
            return bytes(3 * (size - 1)) + bytes((200, 200, 200))
        if self.trial == LAST or seconds >= TEST:
            self.tested, self.after = None, True
            return None
        if self.one_color:
            return bytes((0, 200, 0)) * size
        step = int(seconds)
        if step == 3 and count >= 4:
            return bytes((200, 0, 0)) * (size // 4) + bytes((200, 200, 200)) * (size - size // 4)
        return bytes([(200, 0, 0), (0, 200, 0), (0, 0, 200), (200, 200, 200)][step]) * size


def hsv(rgb):
    """(hue 0-1, saturation 0-1, value 0-1) of three bytes."""
    import colorsys
    return colorsys.rgb_to_hsv(*(v / 255 for v in rgb))
