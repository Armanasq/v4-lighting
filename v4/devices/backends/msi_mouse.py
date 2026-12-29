"""The MSI M99 Pro mouse (04d9:a31c, a Holtek chip that calls itself E-Signal), through a small program that runs as root.

Linux gives the mouse's light controls no device file, and access to the whole mouse would be far more than the light needs.
So only native/mouse_light.c opens it. The setup job "mouse" installs that. See docs/MSI_M99_CAPTURE.md.

It keeps what it is sent without power (tests/hardware/mouse_storage.py), in a memory that wears out. So this light is never
streamed: it gets the main color of the look, or one of its own effects that comes near it, and only after the choice has stood still
for two seconds, or for ten if the last change is not longer ago, so that a color being dragged costs one change and 6 a minute are enough. Keys, sound and
the app in front change nothing (Light.one_color). The hard limit for changes, 50 a day and 1000 a year, is in the program that runs as root; the
last 10 of them are kept for start(), when the user asks for the rainbow that the other lights keep to.
The mouse keeps its color when the app ends, so that starting it again costs nothing. Its old lighting comes back when the
user switches the mouse off, see find().
"""
import errno
import json
import math
import os
import subprocess
import sys
import time

from ...core import calibration
from ...system import setup
from .. import shapes, wear
from ..base import Light, NotReady

COMMAND = ["pkexec", "--disable-internal-agent", str(setup.MOUSE)]
RETRY, AFTER_FAILURE = 30, 600  # seconds until find() asks again, and after a failed change
TRIES = 3  # failed changes to the same light, then it is left alone until another one is wanted: each may have worn its memory
STILL, AGAIN = 2, 10  # seconds that a choice must stand still, and as long as the last change is not longer ago than AGAIN
LOG, FOR_LOOKS = "mouse.json", wear.MOST  # when the light was changed, so many of the changes of a day may be for looks
FULL, GONE = 3, 4  # exit codes of the program

# 8 is steady: the owner saw a steady green on 24 December 2026. That is the numbering of the Ardor Fury, which has the same
# firmware release, so the other names are taken from there. On an older MSI M99 1 is steady, 2 breathing and 8 slide.
EFFECTS = {"off": 0, "ripple": 1, "lightning": 2, "neon": 3, "wave": 4, "reaction": 5, "trail": 6, "drag": 7, "steady": 8,
           "yo-yo": 9, "marbles": 10, "stars": 11}
COLORLESS = "off", "neon", "wave", "marbles"  # these don't use the one color
# Patterns with a rainbow that all its lights go through together, or that runs across them; and others that come near.
RAINBOWS = {"sync": "neon", "drift": "neon", "cycle": "neon", "wave": "wave", "radial": "wave", "spiral": "wave"}
NEAR = {"breathe": "ripple", "heartbeat": "ripple", "stars": "stars", "comets": "trail", "scanner": "yo-yo"}
SPEEDS = 2, 4, 8, 16  # seconds a round: up to these the speed is 4, 3, 2, 1, and else 0. Assumed, not measured


def coded(name, speed=3, brightness=255):
    """The effect as the program takes it: number and two values. Speed is 0 to 4, brightness 0 to 255."""
    values = {"off": (0, 0), "lightning": (speed, 0), "neon": (speed, brightness), "wave": (speed, brightness), "trail": (2, 0), "drag": (2, 0),
              "yo-yo": (brightness, (4 - speed) << 4), "marbles": (brightness, 4 - speed)}.get(name, (brightness, 0))
    return bytes((EFFECTS[name], *values)).hex()


# What the user may choose: whether a speed and a brightness change it.
CHOICES = {name: (coded(name, 0) != coded(name, 4), coded(name, 3, 0) != coded(name, 3, 255)) for name in EFFECTS if name != "off"}


def near(look):
    """(own effect, speed) that comes near a look, see Player.meant, or None for one that is best shown as a steady color."""
    colors = look["colors"]
    channels = [max(c >> shift & 255 for c in colors) - min(c >> shift & 255 for c in colors) for shift in (16, 8, 0)] if colors else [0]
    name = (RAINBOWS if min(channels) > 128 else NEAR).get(look["pattern"])
    return name and (name, 4 - sum(look["seconds"] > limit for limit in SPEEDS))


def ask(*arguments):
    """(exit code, what the program says). It takes about half a second and limits its own waiting."""
    done = subprocess.run([*COMMAND, *arguments], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    try:
        said = json.loads(done.stdout)
    except ValueError:
        said = {}
    if done.returncode not in (0, FULL) or not said:
        error = errno.ENODEV if done.returncode == GONE else errno.EACCES if done.returncode in (126, 127) else errno.EIO
        raise OSError(error, (done.stderr.strip().splitlines() or [os.strerror(error)])[-1])
    return done.returncode, said


def changes(more=0):
    return wear.changes(LOG, more, time.time())


def _when(seconds):
    return time.strftime("at %H:%M" if seconds < wear.DAY else "on %d %B %Y", time.localtime(time.time() + seconds))


def named(folder):
    """The mouse as it calls itself."""
    words = []
    for file in ("manufacturer", "product"):
        try:
            words.append((folder / file).read_text(errors="replace").strip())
        except OSError:
            pass
    return " ".join(filter(None, words)) or f"Mouse {setup.MOUSE_ID}"


def _within(value, low, high, standard):
    return min(max(int(value), low), high) if type(value) in (int, float) and value == value else standard


class Mouse(Light):
    """One color for the whole mouse. `options`: "effect", a name in EFFECTS, if it should not follow the look, with "speed" 0 to
    4 and "brightness" 0 to 100; and "color", if that should not follow it."""
    fps, one_color, effects = 2, True, CHOICES
    feed = "maker"
    state = None

    def __init__(self, usb, options):
        self.usb, self.device = usb, shapes.matrix(setup.MOUSE_ID, named(usb[0]), "mouse", 1, 1)
        self.tune(options)
        self.told, self.wanted, self.since, self.rest, self.failed = {}, None, 0., 0., (None, 0)
        try:
            self.power = time.monotonic() - int((usb[0] / "power/connected_duration").read_text()) / 1000
        except (OSError, ValueError):
            self.power = None
        said = ask("read")[1]
        self.take(said)
        if said["left"] < 1:
            self.full(said)

    def tune(self, options):
        self.choice = options.get("effect") if options.get("effect") in EFFECTS else None
        self.speed = _within(options.get("speed"), 0, 4, 3)
        self.level = round(_within(options.get("brightness"), 0, 100, 100) * 2.55)
        color = options.get("color")
        self.color = f"{color:06x}" if type(color) is int and 0 <= color <= 0xFFFFFF else None

    def take(self, said):
        self.now = said["color"], said["effect"]
        self.told.update({"firmware": said["release"], "changes left": said["left"]})

    def full(self, said):
        """Ask for nothing until the time that the program names."""
        self.rest, self.state = time.monotonic() + said["wait"], f"At its limit for changes, next {_when(said['wait'])}"

    def facts(self):
        return self.told

    @property
    def effect(self):
        """The name of its own effect that it shows, or "" for a plain color."""
        number = int(self.now[1][:2] or "0", 16)
        return next((name for name, known in EFFECTS.items() if known == number and name not in ("off", "steady")), "")

    @property
    def clock(self):
        return {"effect": self.now[1], "since": self.power, "number": self.usb[1]} if self.effect == "neon" and self.power is not None else None

    def target(self, frame):
        """(color, effect) for the program."""
        name, speed, level = self.choice, self.speed, self.level
        color = self.color or frame.hex()
        if not any(frame):
            name = "off"
        elif not name:
            hint = self.look.get("mouse_effect") if self.look else None
            name, speed = (hint, self.speed) if hint in EFFECTS else self.look and near(self.look) or ("steady", 3)
            if name in COLORLESS:  # the others are dimmed by their color
                level = round(self.level * self.look["level"])
        return self.now[0] if name in COLORLESS else color, coded(name, speed, level)

    def draw(self, frame):
        now, wanted = time.monotonic(), self.target(frame)
        if wanted != self.wanted:
            self.wanted, self.since = wanted, now
        if self.usb not in setup.mice():
            raise OSError(errno.ENODEV, os.strerror(errno.ENODEV))
        if wanted == self.now:
            self.state = None
        elif now >= self.rest and self.failed != (wanted, TRIES):
            made = changes()
            still = AGAIN if made and time.time() - made[-1] < AGAIN else STILL
            wait = math.ceil(self.since + still - now)
            over = len(made) + self.cost(wanted) - FOR_LOOKS
            if over > 0:
                self.state = f"Its changes for today are used up, next {_when(sorted(made)[over - 1] + wear.DAY - time.time())}"
            elif wait > 0:
                self.state = f"Follows in {wait} s" if wait <= 90 else f"Follows in {wait / 60:.0f} minutes"
            else:
                self.write(wanted)

    def cost(self, wanted):
        return sum(new != old for new, old in zip(wanted, self.now))

    def start(self):
        """On purpose, now: the rainbow that it should show and does not yet, for the other lights to keep to."""
        if self.wanted and self.wanted != self.now and int(self.wanted[1][:2], 16) == EFFECTS["neon"]:
            self.write(self.wanted)

    def write(self, wanted):
        cost, begin, before = self.cost(wanted), time.monotonic(), self.now[1]
        try:
            code, said = ask("set", *wanted)
            if code != FULL:
                changes(cost)
        except OSError as error:
            changes(cost)
            calibration.disturb(self.device.id)
            if error.errno == errno.ENODEV:
                raise
            self.now = self.now[0], ""  # it may have taken a part
            self.failed = wanted, self.failed[1] + 1 if self.failed[0] == wanted else 1
            self.rest, self.state = time.monotonic() + AFTER_FAILURE, f"Did not take the color ({error.strerror})"
            return
        self.take(said)
        self.state = None
        if code != FULL:
            calibration.disturb(self.device.id)
            if self.clock and self.now[1] != before:
                calibration.started(self.device.id, self.clock, (begin + time.monotonic()) / 2)
        if code == FULL:
            self.full(said)

    def release(self):
        """Nothing: see the top of this file."""


def give_back():
    """Show the lighting again that the mouse had before the app. Returns the seconds until the limit allows it, or 0."""
    said = ask("read")[1]
    old = said.get("first")  # missing if what it shows is not ours
    if not old or old == f"{said['color']} {said['effect']}":
        return 0
    code, now = ask("set", *old.split())
    if code == FULL:
        return now["wait"]
    changes(sum(new != before for new, before in zip(old.split(), (said["color"], said["effect"]))))
    return 0


_rest = 0., ""  # until when find() asks nothing, and why
_given = None   # the mouse that has its old lighting back since it was switched off


def find(known, options):
    """"lights": {"msi_mouse": {"on": false}} switches it off, which gives its old lighting back. Other options: see Mouse."""
    global _rest, _given
    if sys.platform == "win32":
        from . import msi_windows
        return msi_windows.find(known, options)

    mice, off, why = setup.mice(), options.get("on") is False, options.get("why", {})
    if not off:
        _given = None
    if not mice or setup.MOUSE_ID in known or off and (_given == mice[0] or not setup.done("mouse")):
        return []
    if not setup.done("mouse"):
        raise why.setdefault(setup.MOUSE_ID, NotReady("V4 Lighting needs permission to control the light of the mouse", "mouse"))
    if time.monotonic() < _rest[0]:
        raise why.setdefault(setup.MOUSE_ID, NotReady(_rest[1]))
    try:
        if not off:
            return [Mouse(mice[0], options)]
        wait = give_back()
        if wait:
            _rest = time.monotonic() + wait, "The mouse gets its old lighting back later: it is at its limit for changes"
            raise why.setdefault(setup.MOUSE_ID, NotReady(_rest[1]))
        _given = mice[0]
        return []
    except OSError as error:
        _rest = time.monotonic() + RETRY, f"The mouse did not answer ({error.strerror})"
        raise why.setdefault(setup.MOUSE_ID, NotReady(_rest[1])) from None
