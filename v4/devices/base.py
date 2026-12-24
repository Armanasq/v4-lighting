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
from abc import ABC, abstractmethod

from ..core.scene import Device
from ..core.settings import write

# How sure a backend is that its lights do what it says. The window shows these words. A check against a stand-in of our own proves nothing here.
TESTED = "tested on a real device"
PROGRAM = "tested on another project's own program"
WRITTEN = "written from the standard, not tried"


class NotReady(Exception):
    """The lights can't be reached. The message is shown; `fix` names a setup job that solves it."""
    def __init__(self, message, fix=None):
        super().__init__(message)
        self.fix = fix


def number(ids, there):
    """Brings `ids`, {(vendor:product, what tells it from another of its model): its id}, up to date with the devices that are `there` now. Two of
    one model keep their ids when one of them goes: otherwise the other is found once more under the free one, and lit by two drivers."""
    for gone in ids.keys() - set(there):
        del ids[gone]
    for model, which in there:
        if (model, which) not in ids:
            ids[model, which] = next(id for id in itertools.chain([model], (f"{model}#{n}" for n in itertools.count(2))) if id not in ids.values())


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
    fps = 30     # the most frames per second it should get
    map = "assumed"  # who says where its LEDs are: "device" (it reported them), "published" (a source for the model) or "assumed"
    proof = WRITTEN  # TESTED, PROGRAM or WRITTEN: for this model, not for the family
    closing = 2  # seconds the hub waits for release() at the end, all lights at the same time
    one_color = False  # True if every change wears it out: its frames and `look` then depend on nothing but the settings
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

    @abstractmethod
    def draw(self, frame: bytes):
        """Show device.rows * device.columns * 3 bytes of RGB, row by row."""

    @abstractmethod
    def release(self):
        """Give the device back to its own lighting and close it. Never stores anything in the device."""

    def start(self):
        """On purpose: start the rainbow of its own that it should show, if it has one and does not yet. See `clock`."""

    def facts(self):
        """{"firmware", "serial"} as far as known. Serial numbers are private: never log them."""
        return {}
