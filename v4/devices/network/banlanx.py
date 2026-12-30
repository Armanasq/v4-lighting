"""The BanlanX SP548E over Bluetooth, a controller for strips whose LEDs can be addressed one by one.

Sources: the UniLED integration for Home Assistant (MIT, github.com/monty68/uniled, lib/ble/banlanx_6xx.py) and its
fork github.com/Bojumbo/banlanx (lib/sptech_model.py, lib/net/sp53x_54xe.py) for the messages and model codes. That
long answers come in numbered parts was read from an SP548E with firmware V3.0.19. The code is our own.

These messages give the whole strip one color, or start an effect of the controller itself. PIECES is in neither of them: it was
read in the public dump of an SP548E's firmware (github.com/openshwprojects/FlashDumps, IoT/BK7238), where the command 0x63 takes an
effect and 14 pieces of (chips, red, green, blue), the table that ends the answer to QUERY. It must come in one Bluetooth message.
Its user saw single regions light up where they were meant to, and two at once in two colors, on 24 December 2026.
It stores a color in its memory only when that stays: when its plug was pulled among 31 colors, half a second each, it came
back with the one before them, which had stayed for 30 s (tests/hardware/strip_storage.py, 24 December 2026). message() is the only way out and lets nothing pass that changes how the controller is set up: number and kind
of LEDs, order of colors (it tells the one it has, by its number in ORDERS: sptech_model.py L318 and chips.py L58-81), what happens at power-on, names, Wi-Fi, firmware.
"""
import ctypes
import functools
import itertools
import logging
import math
import operator
import time
from collections import deque

from . import bluetooth, net, store
from .. import wear
from ...system import setup
from ..base import ORDERS, TESTED
from .light import LINEAR, NetworkLight, hsv

NAME, PORT, NEEDS = "BanlanX SP548E", None, ()
HINT = "Connects over Bluetooth without pairing. The BanlanX app on a phone can't be connected at the same time."
SOURCE = "the controller"
SIZE = "assumed, the controller does not report it, until you set it on the desk"
MAKER, MODELS, SPI_RGB = 20563, {0x63: "SP548E", 0x69: "SP548E"}, 0x06
CHARACTERISTIC = "ffe1"
WARNING = "It can keep a still color by itself, but not a moving pattern. Those run as effects of its own."
QUERY, POWER, BRIGHTNESS, COLOR, MODE, SPEED, PIECES = 0x02, 0x50, 0x51, 0x52, 0x53, 0x54, 0x63
SOLID, DYNAMIC, CUSTOM = 1, 3, 7   # modes
SLOTS = 14     # pieces in its table, each of 0 to 150 chips and one color
ASKS = 4
BROKEN = 600   # seconds until a light is reached again whose connection broke after the changes of the day were used up
LOOKS = 30     # so many of the changes that its memory takes in a day may be for colors and effects. The others are for giving it back
USED = "Shows colors in place of its own effects today: its changes are used up"
FAST = 60      # frames a second that we ask for; the link decides how many of them are sent
STAY, CLOSE = 2.5, 100.   # borders between pieces stay while the sum of squares they are off by is at most so many times the least, and this for each chip
COLORS = "red", "green", "blue", "yellow", "cyan", "purple", "white"
_PAIRS = [f"{a} and {b}" for i, a in enumerate(COLORS) for b in COLORS[i + 1:]]
EFFECTS = (  # of DYNAMIC, counted from 1
    *("Rainbow " + name for name in ("flow", "meteor", "comet", "segments", "wave", "jump", "stars", "spin")),
    *("Fire " + name for name in ("red and yellow", "red and purple", "green and yellow", "green and cyan", "blue and purple",
                                  "blue and cyan")),
    *("Comet " + c for c in COLORS), *("Meteor " + c for c in COLORS), *("Snake fading " + p for p in _PAIRS),
    *("Wave " + c for c in COLORS), *("Wave " + p for p in _PAIRS), *("Stars " + c for c in COLORS),
    *(f"Stars on {c}" for c in COLORS[:-1]), *(f"White stars on {c}" for c in COLORS), *("Breathing " + c for c in COLORS),
    *("Stacking " + c for c in COLORS), "Stack in all colors",
    *("Stack " + p for p in ("red and green", "green and blue", "blue and yellow", "yellow and cyan", "cyan and purple",
                             "purple and white")),
    *("Snake " + p for p in ("red, blue and white", "green, yellow and white", "red, green and white", "red and yellow",
                             "red and white", "green and white")),
    *("Spinning comet " + c for c in COLORS), *("Spinning dot " + c for c in COLORS), *("Spinning segment " + c for c in COLORS),
    "Gradient")
# The patterns of our engine and what comes near them here, chosen by the names of the effects: how they really look, and
# how fast each speed is, was not seen yet. {} takes the names of colors. Patterns that are not here come as frames.
NEAR = {
    # of all colors, of one, of two. What changes the whole strip at once comes as frames: exact colors, in step with the desk
    **dict.fromkeys(("wave", "radial", "spiral", "plasma", "helix", "ocean", "borealis", "pond", "snake"),
                    ("Rainbow flow", "Wave {}", "Wave {} and {}")),
    **dict.fromkeys(("fire", "lava"), (None, None, "Fire {} and {}")),
    **dict.fromkeys(("comets", "scanner", "traffic", "radar"), ("Rainbow comet",) + ("Comet {}",) * 2),
    **dict.fromkeys(("rain", "matrix"), ("Rainbow meteor",) + ("Meteor {}",) * 2),
    **dict.fromkeys(("stars", "fireflies"), ("Rainbow stars",) + ("Stars {}",) * 2),
}
FASTEST = 7, 1.5   # speed for patterns of this many seconds and less. Not more: 10 might flash too fast
SLOWEST = 1, 40.
FLOWS = "Rainbow flow", "Wave", "Rainbow comet", "Comet", "Rainbow meteor", "Meteor"  # these travel along the strip. One chip lights
FLOWING = 9, 10    # 50 mm there, so slow ones are seen to jump: its user found 4 stepping and 10 smooth
BYTE = range(256)
ALLOWED = {QUERY: (range(1, 2),), POWER: (range(2),), BRIGHTNESS: (range(1), BYTE), COLOR: (BYTE,) * 4, SPEED: (range(1, 11),),
           PIECES: (range(1, 2), *(range(151), BYTE, BYTE, BYTE) * SLOTS)}


def message(command, *values, known=()):
    """The bytes of one allowed message. `known` is the (mode, effect) that the controller itself has reported."""
    if command == MODE:
        good = len(values) == 2 and all(type(v) is int for v in values) and (
            values in ((SOLID, 1), (CUSTOM, 1), known) or values[0] == DYNAMIC and 0 < values[1] <= len(EFFECTS))
    else:
        limits = ALLOWED.get(command, ())
        good = limits and len(values) == len(limits) and all(type(v) is int and v in limit for v, limit in zip(values, limits))
    if not good:
        raise ValueError("This message is not allowed")
    return bytes((0x53, command, 0, 1, 0, len(values), *values))


def state(parts):
    """What the answer to QUERY says. ValueError if it is not one from an SPI RGB controller, whole and in order."""
    if not parts or any(len(p) < 6 or p[:3] != bytes((0x53, QUERY, 0)) or p[5] != len(p) - 6 or p[3] != len(parts) or p[4] != i
                        for i, p in enumerate(parts)):
        raise ValueError("The controller gave an unknown answer")
    data, chunks = b"".join(p[6:] for p in parts), {}
    if not data or data[0] > 1:
        raise ValueError("The controller gave an unknown answer")
    at, width = 1, data[0] + 1
    while at < len(data):
        start = at + 1 + width
        size = int.from_bytes(data[at + 1:start], "big")
        chunks[data[at]] = data[start:start + size]
        at = start + size
    about, now = chunks.get(1, b""), chunks.get(3, b"")
    if at != len(data) or len(about) < 17 or len(now) < 26 or about[10] != SPI_RGB:
        raise ValueError("The controller gave an unknown answer")
    table = now[28:28 + 4 * SLOTS] if len(now) >= 28 + 4 * SLOTS and now[27] == SLOTS else b""
    now = now[2:]
    return {"firmware": net.text(about[2:10].decode("ascii", "replace"), 10), "power": int(now[1] > 0), "mode": now[4], "effect": now[5],
            "brightness": now[7], "color": list(now[9:12]), "speed": now[14], "order": now[3], "pieces": list(table)}


@functools.lru_cache(maxsize=None)
def _native():
    """strip_fitted() of native/strip.c, or None where it can't be built."""
    try:
        native = ctypes.CDLL(str(setup.build_driver("strip"))).strip_fitted
    except (OSError, setup.SetupError) as error:
        logging.info("The colors of the strip are fitted without its C part: %s", error)
        return None
    borders = ctypes.POINTER(ctypes.c_int)
    native.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_double, ctypes.c_double, borders, borders, ctypes.c_char_p]
    return native


def fitted(colors, most=SLOTS, last=None):
    """What _fitted() gives, faster where that is possible."""
    before, count = last or [], len(colors)
    if sum(map(operator.ne, colors, colors[1:])) >= most and len(before) <= count + 1 and (native := _native()):  # else there is next to nothing to do
        borders, known, out = (ctypes.c_int * (count + 1))(*before), ctypes.c_int(len(before)), ctypes.create_string_buffer(3 * count)
        if not native(bytes(itertools.chain.from_iterable(colors)), count, most, CLOSE, STAY, borders, known, out):
            if last is not None:
                last[:] = borders[:known.value]
            return list(zip(*[iter(out.raw)] * 3))
    return _fitted(colors, most, last)


def _fitted(colors, most=SLOTS, last=None):
    """The same colors with at most `most` runs of equal ones, near the ones that change the picture least: first the two neighbors
    join that lose least by it, again and again, then every border moves while that helps.
    A border that moves makes a chip jump from one color to the next, however slowly the picture changes. So the borders of the
    picture before, in the list `last`, stay while they are not much worse. The list then has the new ones.
    ponytail: not always the best of all, as that takes a search through all divisions for each frame."""
    borders = [0, *(i for i in range(1, len(colors)) if colors[i] != colors[i - 1]), len(colors)]
    if len(borders) - 1 <= most:
        if last is not None:
            last[:] = borders
        return list(colors)
    sums = [(0, 0, 0)]
    for r, g, b in colors:
        sums.append((sums[-1][0] + r, sums[-1][1] + g, sums[-1][2] + b))

    def kept(a, b):
        """What of the picture is left when chips a to b get their mean, as a sum of squares: the more, the better."""
        (r, g, b_), (s, h, c) = sums[a], sums[b]
        r, g, b_ = s - r, h - g, c - b_
        return (r * r + g * g + b_ * b_) / (b - a)

    def drawn(borders):
        return [color for a, b in zip(borders, borders[1:]) for color in [tuple(round((y - x) / (b - a)) for x, y in zip(sums[a], sums[b]))] * (b - a)]

    old = math.inf  # by how much the last borders are off, if they may stay
    if last and last[-1] == len(colors) and len(last) > most // 2:
        squares = sum(v * v for color in colors for v in color)
        old = squares - sum(kept(a, b) for a, b in zip(last, last[1:]))
        if old <= CLOSE * len(colors) - 1:  # they stay, whatever the search below finds. 1 less, as sums of floats are not exact
            return drawn(last)

    # Of each run, and at each border of the two runs beside it as one: what stays is not worked out again, as this takes most of the time
    alone, joined = list(map(kept, borders, borders[1:])), [0, *map(kept, borders, borders[2:])]
    losses = [math.inf, *(alone[i - 1] + alone[i] - joined[i] for i in range(1, len(joined)))]
    while len(borders) - 1 > most:
        at = losses.index(min(losses))
        alone[at - 1:at + 1] = [joined[at]]
        del borders[at], losses[at], joined[at]
        for i in (at - 1, at):
            if 0 < i < len(losses):
                joined[i] = kept(borders[i - 1], borders[i + 1])
                losses[i] = alone[i - 1] + alone[i] - joined[i]
    inner = range(1, len(borders) - 1)
    fresh = set(inner)  # the borders beside which something changed since they were tried
    for _ in range(len(colors)):
        for i in inner:
            if i not in fresh:
                continue
            fresh.remove(i)
            a, at, b = borders[i - 1:i + 2]
            tried = [(kept(a, new), kept(new, b), new) for new in (at - 1, at + 1) if a < new < b]
            left, right, best = max(tried, key=lambda one: one[0] + one[1], default=(0, 0, at))
            if left + right > alone[i - 1] + alone[i] + 1e-6:
                borders[i], alone[i - 1], alone[i] = best, left, right
                fresh.update((i - 1, i, i + 1))
    if last is not None:
        if old < math.inf and old <= STAY * (squares - sum(alone)) + CLOSE * len(colors):
            borders = list(last)
        last[:] = borders
    return drawn(borders)


def runs(colors):
    """The table for PIECES that shows these colors, chip by chip from the start of the strip, or None if they change too often for it.
    The controller starts again after the last piece, so a long dark one comes at the end."""
    found = []
    for color in colors:
        if found and found[-1][1:] == list(color) and found[-1][0] < 150:
            found[-1][0] += 1
        else:
            found.append([1, *color])
    if len(found) < SLOTS:
        found.append([150, 0, 0, 0])
    return [v for piece in found + [[0, 0, 0, 0]] * (SLOTS - len(found)) for v in piece] if len(found) <= SLOTS else None


def most(chips):
    """How many runs of color a strip of so many chips can show at once: one slot ends the table, and a long run takes one for each 150."""
    return SLOTS - 1 - chips // 150


class Controller:
    read = staticmethod(state)  # what an answer says. sp6xx.py has another one

    def __init__(self, address, fast=False):
        self.link, self.known, self.took = bluetooth.Link(address, CHARACTERISTIC, fast=fast), (), 0.  # seconds the last whole answer took
        self.loose = None  # the last color or table, while it is not confirmed
        self.turns = deque(maxlen=2)  # seconds between two turns of the link: a confirmation takes two of them, or more

    def send(self, command, *values, sure=True):
        """Only a color or a table may go out unconfirmed, for a quick change. The controller has one buffer: what comes right after
        such a message overwrites its bytes (measured on a real one). For the next one of its kind that is harmless, as both have the
        same form. Before anything else it is sent again and confirmed, so two different commands never mix."""
        data = message(command, *values, known=self.known)
        if command not in (COLOR, PIECES):
            sure = True
        if self.loose and self.loose[1] != command:
            self.link.send(self.loose)
        start = time.monotonic()
        self.link.send(data, sure)
        self.loose = None if sure else data
        if sure:
            self.turns.append((time.monotonic() - start) / 2)

    def state(self):
        """Ask, and ask again when a part of the answer was lost: on a real one that happened to 10 of 53 answers of 15 parts."""
        for _ in range(ASKS):
            while self.link.receive(0) is not None:
                pass  # left over
            start = time.monotonic()
            self.send(QUERY, 1)
            parts, end = [], start + 1  # the slowest whole answer took 0.26 s
            while not parts or len(parts[-1]) > 5 and parts[-1][4] + 1 < parts[-1][3]:  # until the last part
                part = self.link.receive(end - time.monotonic())
                if part is None:
                    break
                parts.append(part)
            if parts and (len(parts[0]) < 6 or len(parts) >= parts[0][3]):
                found = self.read(parts)
                self.known, self.took = (found["mode"], found["effect"]), time.monotonic() - start
                return found
        raise TimeoutError("Bluetooth: no answer")

    def close(self):
        self.link.close()


def _mine(device):
    return device["maker"] == MAKER and len(device["data"]) > 1 and device["data"][0] in MODELS


def _ident(device):
    return store.ident("banlanx", device["address"])


def nearby(seconds):
    """[{"address", "name", "serial"}], where the address is only our id for it: the real one stays in here."""
    return [{"address": _ident(d), "name": net.text(d["name"], default=NAME), "serial": d["address"]}
            for d in bluetooth.seen(seconds) if _mine(d)]


def lights(number, port=None):
    def wanted(devices):
        return [d for d in devices if _mine(d) and _ident(d) == number]
    found = wanted(bluetooth.seen(5, wanted))
    if not found:
        raise OSError("not in range")
    device = found[0]
    controller = Controller(device["address"])
    try:
        now = controller.state()
    finally:
        controller.close()
    name = net.text(device["name"], default=NAME)
    return [{"id": number, "family": "banlanx", "address": device["address"], "port": 0, "name": name, "count": 1, "zone": 100,
             **({"pieces": True} if now["pieces"] else {}),
             "length": 5000, "firmware": now["firmware"], "facts": [
                 ["Name", name], ["Model code", f"{device['data'][0]:02X}"], ["Model", MODELS[device["data"][0]], "UniLED's list of model codes"],
                 ["Firmware", now["firmware"]], ["Lights", "SPI RGB strip"], ["Number of LEDs", "not reported"],
                 *([["Color order", ORDERS[now["order"]], "the controller, as set in its maker's app"]] if now["order"] < len(ORDERS) else [])]}]


def named(colors):
    """The different names of colors, in their order, without dark ones if there are others."""
    found = []
    for color in colors:
        hue, saturation, value = hsv((color >> 16, color >> 8 & 255, color & 255))
        name = "white" if saturation < .3 else next(name for end, name in (
            (20, "red"), (75, "yellow"), (150, "green"), (200, "cyan"), (255, "blue"), (345, "purple"), (361, "red")) if 360 * hue < end)
        found.append((value >= .3, name))
    return list(dict.fromkeys(name for bright, name in found if bright or not any(bright for bright, _ in found)))


def near(pattern, colors, seconds):
    """(name of an effect of the controller, speed) that comes near a pattern of ours, or None."""
    names = named(colors)
    if pattern not in NEAR or len(set(colors)) < 2 and pattern in ("wave", "radial", "spiral", "plasma"):
        return None  # these stand still with one color
    rainbow = len(names) > 3 and {"red", "blue"} <= set(names)
    form = NEAR[pattern][0 if rainbow else 1 if len(names) == 1 else 2]
    pairs = [(names[0], names[-1]), (names[-1], names[0]), *itertools.permutations(names, 2)]
    effect = form and next((name for name in (form.format(*pair) for pair in pairs) if name in EFFECTS), None)
    if not effect:
        return None
    (fast, short), (slow, long) = FASTEST, SLOWEST
    if effect.startswith(FLOWS):
        slow, fast = FLOWING
    part = math.log(min(max(seconds, short), long) / short) / math.log(long / short)
    return effect, round(fast + (slow - fast) * part)


class Light(NetworkLight):
    curve = LINEAR
    feed = "user"
    proof = TESTED
    rate = 40.     # colors a second at most. It took 40 without delay. For pieces the link decides, see show()
    repeat = 1     # the last color comes again, confirmed
    delay = .05
    controller = played = None
    broke = -math.inf  # when its connection broke
    counted, denied = 0., None  # when the color left that was counted last; the own effect that it can't have today
    changed = set()  # the lights that start again because the user changed something about them

    def spend(self):
        """Count a color or effect that will stay, and so goes into its memory. False if there were too many of them today."""
        if len(wear.changes(self.worn.file)) >= LOOKS:
            return False
        wear.changes(self.worn.file, 1)
        return True

    def draw(self, frame):
        super().draw(frame)
        # A color that is about to stay. When there were too many today, it is sent again each second, which keeps it out of the memory.
        if self.online and not self.pieces and self.sent is not None and self.sent_at != self.counted and time.monotonic() - self.sent_at >= 1.5:
            self.counted = self.sent_at
            self.keep = None if self.spend() else 1.

    def lost(self, error):
        if self.online:
            self.broke = time.monotonic()
        super().lost(error)

    def wanted(self, now):
        """Its own effects stay too. When there were too many today, our colors come instead: they can be kept out of its memory."""
        own = super().wanted(now)
        if own and own != self.own:
            if own != self.denied and self.spend():
                self.denied = None
            else:
                self.denied, own = own, None
                self.state = USED
        elif self.state == USED and own != self.denied:
            self.state = self.lit
        return own

    def release(self):
        if self.gone:
            Light.changed.add(self.entry["id"])
        super().release()

    def like(self, look):
        colors = look["colors"]
        if self.entry.get("order"):  # its own effects show the colors in the wrong order too: the one is taken that then looks right
            colors = [int.from_bytes(self.arranged(color.to_bytes(3, "big")), "big") for color in colors]
        found = near(look["pattern"], colors, look["seconds"])
        return found and {"effect": EFFECTS.index(found[0]) + 1, "speed": found[1], "brightness": 255}

    @property
    def effect(self):
        return EFFECTS[self.own["effect"] - 1] if self.own else ""

    @property
    def link(self):
        return self.controller and self.controller.link

    def open(self):
        # What it gets back at the end stays, so that is counted at the start. One that we lit already goes on: not after a lost connection, and
        # not after its user changed its length, should it stay dark for the rest of the day.
        new = self.known.frame is None
        if new and self.entry["id"] not in self.changed and len(wear.changes(self.worn.file)) >= wear.MOST:
            raise net.Refused("Keeps its light today: its changes are used up")
        if not new and time.monotonic() < self.broke + BROKEN and len(wear.changes(self.worn.file)) >= wear.MOST:
            error = net.Refused("Its connection breaks too often today. It keeps its light for a while, as each break wears its memory")
            error.pause = self.broke + BROKEN - time.monotonic()
            raise error
        self.controller = Controller(self.entry["address"], fast=not self.entry.get("gentle"))
        before = self.controller.state()
        self.measured(self.controller.took)  # not the asking again: that would plan its colors up to 0.5 s too early
        self.solid, self.speed, self.played, self.borders = False, before["speed"], {}, []
        if before["pieces"] and not self.entry.get("pieces"):  # added before we knew that it can do this
            for entry in store.lights():
                if entry["id"] == self.entry["id"]:
                    store.put({**entry, "pieces": True})
            raise OSError("starts again, region by region")
        # Each message starts anew the 2 s that a picture must stay before its memory takes it (read in the dump, and as measured with
        # colors). So while we light its pieces, one comes every second, and nothing that we show wears that memory out.
        self.pieces = bool(self.entry.get("pieces"))
        self.keep, self.fps = (1., FAST) if self.pieces else (None, 30)
        wear.changes(self.worn.file, 1)  # also when it was only lost: 2 s after the connection broke it stored what it showed
        self.changed.discard(self.entry["id"])
        return before

    def shows(self, state, frame):
        """Only asked in a new start. Of its pieces the place of each is not compared, only the way in which we light them."""
        if isinstance(frame, dict):
            ours = {"mode": DYNAMIC, **frame}
        elif self.entry.get("pieces"):
            ours = {"mode": CUSTOM, "speed": 10, "brightness": 255}
        else:
            ours = {"mode": SOLID, "brightness": 255, "color": list(frame.translate(LINEAR))}
        return {"power": 1, **ours}.items() <= state.items()

    def check(self):
        if self.controller.loose:  # in the middle of a change: a confirmed color tells as much, in a third of the time
            self.controller.send(self.controller.loose[1], *self.controller.loose[6:])
        else:
            self.controller.state()

    def show(self, frame):
        if not self.solid:
            self.controller.send(POWER, 1)
            self.controller.send(*((BRIGHTNESS, 0, 255) if self.pieces else (MODE, SOLID, 1)))
            if self.pieces:  # Between two drawings of a table it leaves out 10 - speed passes, and one takes about 41 ms, as it sends 1200
                self.controller.send(SPEED, 10)  # LEDs (0x288ca and 0x28b58 in the dump). At 5, as it was, that is 4 pictures a second
                self.speed = 10
            self.solid, self.played = True, {}
        # Its LEDs give light in proportion to the number, screens don't. Without this a color that comes in jumps: 0 to 42 of 255
        # is hardly seen on a screen, and was the "abrupt" that its user saw in slow changes on 24 December 2026.
        if self.pieces:
            colors = list(zip(*[iter(frame)] * 3))
            table = runs(fitted(colors, most(len(colors)), self.borders))
            self.controller.send(PIECES, 1, *(v if i % 4 == 0 else LINEAR[v] for i, v in enumerate(table)), sure=not self.again and bool(self.controller.loose))
            # Of two pictures in one turn of the link the controller only shows the second, and a light that moves leaves out a place.
            # On 24 December 2026 the turns came each 45 ms, and each 15 ms after the laptop was told to, see bluetooth.Link.hurry().
            # A tenth more than the turns: frames come 60 times a second, and one that is a little early must not wait for the next.
            self.rate = 1.1 / max(min(self.controller.turns), .001)
        else:
            self.controller.send(COLOR, *frame.translate(LINEAR), 255, sure=not self.again)

    def play(self, own):
        """An effect of the controller itself. It runs without us, so this sends at most four messages, and only for what changes."""
        send, before = self.controller.send, self.played
        self.solid, self.speed, self.played = False, own["speed"], dict(own)
        if not before:
            send(POWER, 1)
        if own["effect"] != before.get("effect"):
            send(MODE, DYNAMIC, own["effect"])
        if own["speed"] != before.get("speed") or own["effect"] != before.get("effect"):
            send(SPEED, own["speed"])
        if own["brightness"] != before.get("brightness"):
            send(BRIGHTNESS, 0, own["brightness"])

    def restore(self, before):
        """`before` is from a file, and message() checks it like everything else."""
        send = self.controller.send
        self.controller.known = before["mode"], before["effect"]
        if before.get("pieces"):
            send(PIECES, 1, *before["pieces"])
        send(MODE, SOLID, 1)  # it takes a color only in this mode
        send(COLOR, *before["color"], before["brightness"])
        if before["mode"] != SOLID:
            send(MODE, before["mode"], before["effect"])
        if self.speed != before["speed"]:
            send(SPEED, before["speed"])
        send(POWER, before["power"])

    def shut(self):
        if self.controller:
            self.controller.close()
            self.controller = None
