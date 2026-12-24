"""The MSI M99 Pro mouse (04d9:a31c, a Holtek chip that calls itself E-Signal), through a small program that runs as root.

Linux gives the mouse's lighting channel no device file. Access to the whole mouse would be more than the light needs, so
only native/mouse_light.c opens it, and system/setup-mouse.sh installs that if the user wants it. See docs/MSI_M99_CAPTURE.md.

On its siblings every change goes to permanent memory, which wears out. So this light never moves: the service gives it the
main color of the look (Light.one_color), and it is written only after it has stood still. The hard limit is in the program.
"""
import errno
import json
import os
import subprocess
import time
from pathlib import Path

from .. import shapes
from ..base import Light, NotReady

ID, VENDOR, PRODUCT = "04d9:a31c", "04d9", "a31c"
USB = Path("/sys/bus/usb/devices")
HELPER = Path("/usr/local/libexec/v4-lighting/mouse-light")
COMMAND = ["pkexec", "--disable-internal-agent", str(HELPER)]
STILL, RETRY, AFTER_FAILURE = 3, 30, 600  # seconds: a color must stand still, until find() asks again, and after a failed change
FULL, GONE = 3, 4  # exit codes of the program

# Which effect is steady: 8 (as on the Ardor Fury) or 1 (as on the MSI M99). The mouse stores both, so only somebody who
# looks at it can tell. While this is None the mouse is left alone.
STEADY = None

# What the numbers mean on the siblings with the same commands. All of them agree on these; 1, 2 and 8 differ.
EFFECTS = {0: "off", 3: "neon", 4: "wave", 5: "reaction", 6: "trail", 7: "drag", 9: "yo-yo", 10: "marbles", 11: "stars"}
COLORLESS = {0, 3, 4, 10}  # these have colors of their own
DIFFERENT = {8: {8: "steady", 1: "ripple", 2: "lightning"}, 1: {1: "steady", 2: "breathing", 8: "slide"}}


def numbers():
    """{name: number} of the effects."""
    return {name: number for number, name in (EFFECTS | DIFFERENT.get(STEADY, {})).items()}


def coded(name, speed=3, brightness=255):
    """The effect as the program takes it: number and two values. Speed is 0 to 4, brightness 0 to 255."""
    number = numbers()[name]
    values = {0: (0, 0), 2: (speed, 0), 3: (speed, brightness), 4: (speed, brightness), 6: (2, 0), 7: (2, 0),
              9: (brightness, (4 - speed) << 4), 10: (brightness, 4 - speed)}.get(number, (brightness, 0))
    return bytes((number, *values)).hex()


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


def plugged():
    """[(folder in /sys, number since it was plugged in)] of every such mouse."""
    found = []
    for folder in USB.glob("*"):
        try:
            if ((folder / "idVendor").read_text().strip(), (folder / "idProduct").read_text().strip()) == (VENDOR, PRODUCT):
                found.append((folder, (folder / "devnum").read_text().strip()))
        except OSError:
            pass  # an interface, or just unplugged
    return found


def named(folder):
    """The mouse as it calls itself."""
    words = []
    for file in ("manufacturer", "product"):
        try:
            words.append((folder / file).read_text(errors="replace").strip())
        except OSError:
            pass
    return " ".join(filter(None, words)) or f"Mouse {ID}"


def _within(value, low, high, standard):
    return min(max(int(value), low), high) if type(value) in (int, float) and value == value else standard


class Mouse(Light):
    """One color for the whole mouse. `options`: "effect" (a name from numbers()), "speed" 0 to 4, "brightness" 0 to 100 for
    that effect, and "color" if it should not follow the look."""
    fps, one_color = 2, True
    state = None

    def __init__(self, usb, options):
        self.usb, self.device = usb, shapes.matrix(ID, named(usb[0]), "mouse", 1, 1)
        effect = options.get("effect")
        self.effect = coded(effect if effect in numbers() else "steady", _within(options.get("speed"), 0, 4, 3),
                            round(_within(options.get("brightness"), 0, 100, 100) * 2.55))
        color = options.get("color")
        self.color = f"{color:06x}" if type(color) is int and 0 <= color <= 0xFFFFFF else None
        self.told, self.last, self.since, self.rest = {}, None, 0., 0.
        self.take(ask("read")[1])

    def take(self, said):
        self.now = said["color"], said["effect"]
        self.told.update({"firmware": said["release"], "changes left": said["left"]})

    def facts(self):
        return self.told

    def draw(self, frame):
        now = time.monotonic()
        if frame != self.last:
            self.last, self.since = frame, now
        if self.usb not in plugged():
            raise OSError(errno.ENODEV, os.strerror(errno.ENODEV))
        effect = self.effect if any(frame) else coded("off")
        wanted = self.now[0] if int(effect[:2], 16) in COLORLESS else self.color or frame.hex(), effect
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
        """Nothing: the mouse keeps its color, because giving back the old one would be two more changes."""


_rest = 0., ""  # until when find() asks nothing, and why


def find(known, options):
    """Only after the user switched it on: "lights": {"msi_mouse": {"on": true}}."""
    global _rest
    if STEADY is None or options.get("on") is not True or ID in known:
        return []
    mice = plugged()
    if not mice:
        return []
    if not HELPER.exists():
        raise NotReady("The mouse needs a small program that runs as administrator: see system/setup-mouse.sh")
    if time.monotonic() < _rest[0]:
        raise NotReady(_rest[1])
    try:
        return [Mouse(mice[0], options)]
    except OSError as error:
        _rest = time.monotonic() + RETRY, f"The mouse did not answer ({error.strerror})"
        raise NotReady(_rest[1]) from None
