"""Lights on a graphics card's own bus and on Corsair Vengeance RGB memory (DDR4), through a small program that runs as root.

Nobody here has such a card or module, so each stays dark until the user asks for it: see untried.py. Linux only.

No rule opens such a bus to the user: other chips hang on it, and one that is written wrong can keep a computer from starting. So only native/bus_light.c
opens it, which finds the card itself, reads the sign of its light chip before each change and knows a few registers. The setup job "bus" installs that.
This file gives it a mode and a color, never an address. docs/research/memory-bus.md says what is known about each card.

Nobody has measured whether these chips store a color. One guide says that ASUS' cards don't. So a card is never streamed: it gets one still color, or an
effect of its own, once the choice has stood still, and at most 40 a day (wear.py). The hard limit is in the program that runs as root. The color stays
when the app ends, so that starting it again costs nothing. When the user switches the card off, it gets back what it showed before. Memory can't tell what
it showed, so it keeps the last color.

Whatever fails once, such as a color that the card doesn't show afterwards, is left alone until the app starts again.
"""
import errno
import json
import os
import subprocess
import threading
import time
from functools import partial

from ...system import setup
from .. import base, inside, shapes, untried
from ..base import Light, NotReady, first
from ..products import families, fits, products

COMMAND = ["pkexec", "--disable-internal-agent", str(setup.BUS)]
FULL, GONE = 3, 4  # exit codes of the program
# The chips' own effects that a source names. "flashing" of ASUS is left out: nobody knows how fast it flashes
EFFECTS = {"asus-aura-gpu": ("breathing", "cycle"), "galax-gpu": ("breathing", "cycle", "breathing-cycle")}
COLORLESS = "cycle", "breathing-cycle"
MEMORY = "029e:0058"  # not a USB number: Corsair's number at JEDEC, and where the lights of its first module are on the bus
NOT_UNIQUE = 76  # Linux's ENOTUNIQ. Windows has no such name, and this module is read there too
TROUBLE = {errno.EBUSY: "Linux itself uses the address of the light", errno.ENOENT: "Linux has not opened the way to it yet. Restart the computer",
           errno.ENXIO: "The graphics driver does not show the way to the light. For NVIDIA that takes its own driver, for AMD Linux 6.15 or newer",
           NOT_UNIQUE: "There are two such cards, or two ways to its light", errno.ENODEV: "What answers there is not the light that belongs to this model",
           errno.EBADMSG: "It did not take the color",
           errno.EOWNERDEAD: "The computer stopped or was switched off while the app talked to it"}
_alone = threading.Lock()  # one change at a time, so that giving back comes after the last color
_failed = {}  # {id: NotReady}: left alone until the next start
_lit = set()  # the ids that show a color of ours


def ask(*arguments):
    """(exit code, what the program says). It takes about half a second and limits its own waiting."""
    done = subprocess.run([*COMMAND, *arguments], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    try:
        said = json.loads(done.stdout)
    except ValueError:
        said = {}
    if done.returncode in (0, FULL) and said:
        return done.returncode, said
    text = (done.stderr.strip().splitlines() or [""])[-1].removeprefix("bus-light: ")
    code = next((code for code in TROUBLE if os.strerror(code) == text), errno.EIO)
    raise OSError(errno.EACCES if done.returncode in (126, 127) else errno.ENODEV if done.returncode == GONE else code,
                  "It is not there" if done.returncode == GONE else TROUBLE.get(code) or text or "The program for it did not run")


def _given_up(name, what, error):
    """What the user reads about a light that this app stopped talking to. The program for it never forgets a run that did not end, see begin() in bus_light.c."""
    if error.errno == errno.EOWNERDEAD:
        return NotReady(f"The {name} is left alone for good: {error.strerror[0].lower()}{error.strerror[1:]}. If it was only switched off, "
                        f"an administrator can delete /var/lib/v4-lighting/bus-{what}, and the light can be used again")
    return NotReady(f"The {name} is left alone until V4 Lighting starts again: {error.strerror}")


class BusLight(Light):
    """One color for a card, or one for all memory modules together. `options`: "effect", if it should not follow the look."""
    state = None

    def __init__(self, product, options):
        self.what = "memory" if product["id"] == MEMORY else "card"
        self.device = shapes.matrix(product["id"], product["name"], "other", 1, 1)
        self.belongs(families()[product["family"]])
        self.keeps = True  # as far as pictures go: nobody can let it show moving ones. The list says "unknown"
        self.careful()
        self.effects = dict.fromkeys(EFFECTS.get(product["family"], ()), (False, False))
        self.rest = 0.
        self.tune(options)
        said = ask("read", self.what)[1]
        if said.get("first"):  # our color from an earlier run: it has something to give back
            _lit.add(self.device.id)
        self.take(said)

    def tune(self, options):
        self.choice = options.get("effect") if options.get("effect") in self.effects else None
        self.still.shown = None  # the frame can be the same one, and what it stands for another

    def take(self, said):
        """What it shows: "steady ff0000". Of memory only this computer can tell, and only since it was started."""
        name, _, color = str(said.get("now") or base.recall("bus memory")).partition(" ")
        self.now = f"{name} {'000000' if name in COLORLESS else color}"
        self.left = said["left"]

    @property
    def effect(self):
        name = self.now.partition(" ")[0]
        return name if name in self.effects else ""

    def facts(self):
        return {"changes left": self.left}

    def give(self, frame):
        """As every light that may store its colors, but what it shows already costs nothing."""
        if self.target(frame) == self.now:
            self.state, self.still.shown = None, frame
            return False
        if time.monotonic() < self.rest:
            return False
        sent = super().give(frame)
        self.still.sent = False  # nothing is given back at the end, so none is counted for that
        if self.target(frame) != self.now:
            self.still.shown = None  # it did not go out
        return sent

    def target(self, frame):
        name = self.choice if self.choice and any(frame) else "steady"
        return f"{name} {frame.hex() if name not in COLORLESS else '000000'}"

    def draw(self, frame):
        wanted = self.target(frame)
        with _alone:
            try:
                code, said = ask("set", self.what, *wanted.split())
            except OSError as error:
                _failed[self.device.id] = _given_up(self.device.name, self.what, error)
                raise
            _lit.add(self.device.id)
        if code != FULL and self.what == "memory":
            base.remember("bus memory", wanted)
        self.take(said)
        if code == FULL:
            self.rest = time.monotonic() + said["wait"]
            self.state = f"At its limit for changes, next in {max(1, round(said['wait'] / 60))} minutes"
            return False
        self.state = None

    def release(self):
        """Nothing: see the top of this file."""


def _give_back(id):
    """What the card showed before our first color, if the program still knows it. Memory can't tell."""
    _lit.discard(id)
    if id == MEMORY:
        return
    with _alone:
        old = ask("read", "card")[1].get("first")  # missing if what it shows is not ours
        if old:
            ask("set", "card", *old.split())


def there():
    """The products that are in this computer, one entry for all modules. A card that is not in the list is never looked at."""
    facts = [(number, {"pci": pci}) for number, pci in inside.cards()]
    if any(one["type"] == "DDR4" and one["maker"] == "Corsair" and one["part"].startswith("CMR") for one in inside.modules()):
        facts.append((MEMORY, {"part": "CMR"}))
    return [*{product["id"]: product for number, about in facts for product in products().get(number, ())
              if families()[product["family"]]["driver"] == "backends.bus" and fits(product, about)}.values()]


def find(known, options):
    lights, why = [], options.get("why", {})
    for product in there():
        id, chosen = product["id"], {product["id"], f"{product['id']} {product['name']}"} & {*options.get("untried", ())}
        if id in known:
            continue
        refusal = partial(untried.refusal, product, options)
        try:
            if not chosen and id in _lit and setup.done("bus"):
                _give_back(id)
            if refused := refusal() or _failed.get(id):
                why[id] = refused
            elif not setup.done("bus"):
                why[id] = NotReady("V4 Lighting needs permission to control the light of the graphics card or of the memory", "bus")
            else:
                lights.append(BusLight(product, options))
                lights[-1].refused = refusal
        except OSError as error:
            why[id] = _failed[id] = _given_up(product["name"], "memory" if id == MEMORY else "card", error)
    if why and not lights:
        raise first(why)
    return lights
