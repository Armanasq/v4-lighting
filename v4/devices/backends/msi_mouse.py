"""The MSI M99 Pro mouse (04d9:a31c, a Holtek chip that calls itself E-Signal), through a small program that runs as root.

Linux gives the mouse's light controls no device file, and access to the whole mouse would be far more than the light needs.
So only native/mouse_light.c opens it. The setup job "mouse" installs that. See docs/MSI_M99_CAPTURE.md.

On its siblings every change goes to permanent memory, which wears out. So this light is never streamed: it gets the main
color of the look, or one of its own effects that comes near it, and only after the choice has stood still. Keys, sound and
the app in front change nothing (Light.one_color). The hard limit for changes is in the program that runs as root.
"""
import errno
import json
import logging
import os
import subprocess
import time

from ...system import setup
from .. import shapes
from ..base import Light, NotReady

COMMAND = ["pkexec", "--disable-internal-agent", str(setup.MOUSE)]
STILL, RETRY, AFTER_FAILURE = 3, 30, 600  # seconds: a choice must stand still, until find() asks again, and after a failed change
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
    fps, one_color, closing = 2, True, 5
    state = None

    def __init__(self, usb, options):
        self.usb, self.device = usb, shapes.matrix(setup.MOUSE_ID, named(usb[0]), "mouse", 1, 1)
        self.choice = options.get("effect") if options.get("effect") in EFFECTS else None
        self.speed = _within(options.get("speed"), 0, 4, 3)
        self.level = round(_within(options.get("brightness"), 0, 100, 100) * 2.55)
        color = options.get("color")
        self.color = f"{color:06x}" if type(color) is int and 0 <= color <= 0xFFFFFF else None
        self.told, self.wanted, self.since, self.rest = {}, None, 0., 0.
        self.take(ask("read")[1])

    def take(self, said):
        """`now` is what the mouse shows, `old` what it showed before the app, or None if that is the same."""
        self.now, self.old = (said["color"], said["effect"]), said.get("first")
        self.told.update({"firmware": said["release"], "changes left": said["left"]})

    def facts(self):
        return self.told

    @property
    def effect(self):
        """The name of its own effect that it shows, or "" for a plain color."""
        number = int(self.now[1][:2] or "0", 16)
        return next((name for name, known in EFFECTS.items() if known == number and name not in ("off", "steady")), "")

    def target(self, frame):
        """(color, effect) for the program."""
        name, speed, level = self.choice, self.speed, self.level
        color = self.color or frame.hex()
        if not any(frame):
            name = "off"
        elif not name:
            name, speed = self.look and near(self.look) or ("steady", 3)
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
        elif now - self.since >= STILL and now >= self.rest:
            self.write(wanted)

    def write(self, wanted):
        try:
            code, said = ask("set", *wanted)
        except OSError as error:
            if error.errno == errno.ENODEV:
                raise
            self.now = self.now[0], ""  # it may have taken a part
            self.rest, self.state = time.monotonic() + AFTER_FAILURE, f"Did not take the color ({error.strerror})"
            return
        self.take(said)
        self.state = None
        if code == FULL:
            self.rest = time.monotonic() + said["wait"]
            self.state = f"At its limit for changes, next at {time.strftime('%H:%M', time.localtime(time.time() + said['wait']))}"

    def release(self):
        """Give back the lighting it had before the app, if the limit allows it. After a crash the program still knows it."""
        if self.old and self.usb in setup.mice() and ask("set", *self.old.split())[0] == FULL:
            logging.info("%s keeps its color: it is at its limit for changes", self.device.name)


_rest = 0., ""  # until when find() asks nothing, and why


def find(known, options):
    """The user can switch it off or choose an effect: "lights": {"msi_mouse": {"on": false}}, and see Mouse."""
    global _rest
    if options.get("on") is False or setup.MOUSE_ID in known:
        return []
    mice = setup.mice()
    if not mice:
        return []
    if not setup.done("mouse"):
        raise NotReady("V4 Lighting needs permission to control the light of the mouse", "mouse")
    if time.monotonic() < _rest[0]:
        raise NotReady(_rest[1])
    try:
        return [Mouse(mice[0], options)]
    except OSError as error:
        _rest = time.monotonic() + RETRY, f"The mouse did not answer ({error.strerror})"
        raise NotReady(_rest[1]) from None
