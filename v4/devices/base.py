"""The interface that every light implements, whatever it is and however it is connected.

A backend is a module in backends/ (USB, or another program on this computer) or network/ (lights on
the local network) with one function:

    def find(known, options) -> list[Light]

It returns the lights it can drive that are not in `known`, a set of device ids, already opened. It is
called again every few seconds, so it must be quick and must not repeat work for known lights.
`options` holds what the user has set for this backend, such as an approved address. It raises
NotReady if the user has to do something first, and returns [] if there is simply nothing there.

hub.py runs each Light on a thread of its own and always hands it the newest frame. So a Light may
block, may be slow, and need not know about any other.
"""
import contextlib
import hashlib
import itertools
import json
import math
from abc import ABC, abstractmethod

from ..core.scene import Device
from ..core.settings import write
from . import wear
from .power import RISE, STRIP, Supply

# How sure a backend is that its lights do what it says. The window shows these words. A check against a stand-in of our own proves nothing here.
TESTED = "tested on a real device"
PROGRAM = "tested on another project's own program"
WRITTEN = "written from the standard, not tried"
ORDERS = tuple(map("".join, itertools.permutations("RGB")))  # which color each of three bytes lights on a strip: "GRB" shows green for the first
AGAIN = 20  # seconds until a picture that stands still goes to a device with a battery again. It may have slept meanwhile


def keep_ids(ids, there):
    """Gives each device an id in `ids`, {place: id}: its USB number, and with "#2" the second of one model. `there` is {place: number}.
    It keeps that while it is plugged in: ids by position would change for the others when one is unplugged."""
    for gone in ids.keys() - there.keys():
        del ids[gone]
    for place, number in there.items():
        if place not in ids:
            ids[place] = next(id for id in itertools.chain([number], (f"{number}#{n}" for n in itertools.count(2))) if id not in ids.values())


def ordered(frame, order):
    """The frame for a strip whose user saw the colors in this order, one of ORDERS, or None if it is as it should be."""
    if not order:
        return frame
    sent = bytearray(frame)
    for at, color in enumerate(order):
        sent[at::3] = frame["RGB".index(color)::3]
    return bytes(sent)


class NotReady(Exception):
    """The lights can't be reached. The message is shown; `fix` names a setup job that solves it."""
    def __init__(self, message, fix=None):
        super().__init__(message)
        self.fix = fix


def first(why):
    """Of {id: NotReady} the one to raise if no light was found: one that a setup job solves, if there is one."""
    return next((problem for problem in why.values() if problem.fix), None) or next(iter(why.values()))


# What a light showed before our first color, for one that can't go back by itself. It is on disk until the light has it back, so that
# the next start after a crash gives that back and not our own last color. It is gone when the computer starts again.

def _kept(name):
    from ..core import ipc  # only now: it takes the folder from the environment as it is at that moment
    return ipc.RUNTIME / f"before-{hashlib.sha256(name.encode()).hexdigest()[:16]}"


def remember(name, before):
    with contextlib.suppress(OSError):  # then only a crash would keep it from coming back
        _kept(name).parent.mkdir(mode=0o700, exist_ok=True)
        write(_kept(name), json.dumps(before))


def recall(name):
    """That, if it did not come back yet, or None."""
    try:
        return json.loads(_kept(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def forget(name):
    with contextlib.suppress(OSError):
        _kept(name).unlink()


class Light(ABC):
    """One device that is lit. Raise OSError from any method when it is gone; the hub then drops it."""
    device: Device
    fps = 10     # the most frames per second it should get: few, where nobody says. See belongs()
    map = "assumed"  # who says where its LEDs are: "device" (it reported them), "published" (a source for the model) or "assumed"
    proof = WRITTEN  # TESTED, PROGRAM or WRITTEN: for this model, not for the family
    closing = 2  # seconds the hub waits for release() at the end, all lights at the same time
    unlit = False  # True: this app sets no lights of it, only what it keeps itself. It takes no place on the desk and gets no colors
    one_color = False  # True if a change costs something, such as memory or battery: its frames and `look` then depend on nothing but the settings
    because = "it may store each color"  # why it is lit that way, if it is
    keeps = False  # whether it stores each color: True, False or "unknown", see wear.py
    still = None  # a wear.Still, if give() has to hold its changes back: see belongs()
    feed = None  # what feeds it, as "power" of its family: "maker", "port" (its C driver limits that) or "user". Not said, it gets little
    supply = None  # a power.Supply, for one that its user feeds
    look = None  # what the next frame stands for, see Player.meant, or None if it isn't from a look (dark, test, blinking).
                 # For lights that can't follow the frames and have effects of their own
    clock = None  # while it runs a rainbow of its own: {"effect": its code, "since": when it got power, on time.monotonic(), "number": another one
                  # each time}, for core/calibration.py
    effects = {}  # its own effects that the user may set in `options`: {name: (whether a speed changes it, whether a brightness does)}
    tune = None   # tune(options), if it can take over new options while it runs
    lead = 0.    # seconds between draw() and the light changing, so that slow lights can be sent early

    def same(self, options):
        """Whether it would be opened in the same way with these options, and so may stay as it is while the user changes them."""
        return False

    def belongs(self, family):
        """For the constructor, after `device`: what devices/products says about its family."""
        self.keeps, self.feed, self.fps, rest = family["keeps"], family["power"], family["fps"], family.get("still", 0)  # rest: seconds between two changes
        self.still = wear.Still(f"changes-{self.device.id.replace(':', '-')}.json", pause=rest, most=wear.MOST if self.keeps else math.inf) if self.keeps or rest else None
        self.careful()

    def careful(self, moving=False):
        """Give a light that may store each color one still picture, and one that has to rest after a change. `moving`: its user lets it have more,
        which counts only where nobody knows whether it stores them."""
        rests = bool(self.still and self.still.pause)
        if self.keeps or rests:
            before, self.one_color = self.one_color, self.keeps is True or rests or not moving
            self.because = ("many changes may lock its controller up" if rests else "nobody knows whether it stores each color" if self.keeps == "unknown"
                            else Light.because)
            if self.still and before and not self.one_color:
                self.state = None  # it does not wait any more

    def dimmed(self, frame):
        """The frame as what feeds the light can stand it. The same one for all that is not fed by its user."""
        if self.feed in ("maker", "port"):
            return frame
        if not self.supply:
            self.supply = Supply({}, self.device.rows * self.device.columns, STRIP)
        return self.supply.dim(frame, 255 if self.one_color else RISE)

    def give(self, frame):
        """draw(), once this frame may go out and as bright as it may be. Whoever has one for a light calls this. False if nothing was sent."""
        frame = self.dimmed(frame)
        if not self.still:
            return self.draw(frame)
        if self.one_color:
            self.still.wants(frame)
            self.state = frame != self.still.shown and self.still.waits() or None
            if self.state or frame == self.still.shown:
                return False
            self.still.goes()
        self.draw(frame)
        self.still.shown, self.still.sent = frame, True

    @abstractmethod
    def draw(self, frame: bytes):
        """Show device.rows * device.columns * 3 bytes of RGB, row by row. False if nothing was sent because it waits: only what was sent
        shows that the light still works."""

    @abstractmethod
    def release(self):
        """Give the device back to its own lighting and close it. Never stores anything in the device."""

    def refused(self):
        """Why it must be given back now, as NotReady, or None. The hub asks every few seconds, not on the thread that draws."""

    def start(self):
        """On purpose: start the rainbow of its own that it should show, if it has one and does not yet. See `clock`."""

    def facts(self):
        """{"firmware", "serial"} as far as known. Serial numbers are private: never log them."""
        return {}
