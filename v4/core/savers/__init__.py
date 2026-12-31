"""Screen savers that play in the whole place: one world over the keys, the picture on the monitor, the wall behind it and the floor below the desk.

    world = savers.world(said, stage)          said: {"name", "seed", **what the user set}, as show() makes it
    world.light(lamps, t)                      (lights, 3): what each light shows t seconds after the start, in amounts of light, 0 to 1. See stage.Lamps
    world.picture(t)                           up to 64 x 4 numbers for the shader window/shaders/saver_<name>.frag, which draws the same moment

The world is a function of the time, and of a seed. So the service, which lights the lights, and the window on the monitor work it out each for itself, and nothing but the name, the seed
and the moment of the start goes from one to the other. And as it knows its own future, each light and the picture can be given the moment at which it will be seen, however late it is.

What happens comes in acts (Acts), each with chances of its own from the seed and its number. Whoever asks for a moment gets the act that it is in; the next one is made ahead of time.

To add one: a module here with a class World(savers.Base), its row in SAVERS, its shader, and a profile in engine/samples.py. tests/saver_check.py tries every one.
"""
import contextlib
import datetime
import importlib
import math
import random
import threading
from dataclasses import dataclass

import numpy as np

from . import stage as stage_
from .stage import Lamps, Stage, lit

OPENS = 1.6             # seconds in which a world comes out of the dark
WAVE = 900.             # mm/s of the wave of light that answers a touch
PLACES = 64             # of four numbers for the shader
CHAPTER = 300.          # seconds of a world of the lights alone
DARK = .003             # light under which a light goes out
OWN = "own"             # the one that the user puts together


@dataclass(frozen=True)
class Saver:
    label: str
    about: str          # the sentence that one tells a friend
    how: str            # what is real in it
    colors: tuple       # the usual ones
    sets: tuple = ()    # ((names of the colors, colors), ...) to choose from, besides
    much: tuple = ()    # (label, least, most, usual) of how much there is, whole numbers
    moves: bool = True  # whether it is another one each time
    fills: bool = False # `much` is the minutes until something is full, and all of it is seen only after that long
    seen: float = 9.    # seconds after the start of what its small picture shows
    asks: tuple = ()    # ((key, label, ((name, label), ...)), ...) of what else can be chosen, the usual one first


SAVERS = {
    "marble": Saver("The marble", "A glass marble rolls over the keys, runs through a machine on the monitor, is shot out over its edge and comes down on the wall, back to the keys.",
                    "It rolls and falls by the laws of mechanics, eight times slower than on Earth, and the machine is built anew each time.",
                    (0x12C8FF, 0xFFA01E, 0xFF4F9A), (("Blue spark", (0x12C8FF, 0xFFA01E, 0xFF4F9A)), ("Emerald", (0x18F08A, 0xFFB43C, 0x5A7BFF)), ("Ruby", (0xFF2A48, 0x35B8FF, 0xFFC24A))),
                    ("Marbles", 1, 3, 1)),
    "fireflies": Saver("Fireflies", "Fireflies come out of a moonlit wood into your room, now and then fall into step until one flash runs over keys and wall, and one walks over your keys.",
                       "That many of them find into one step, and lose it again, is what the fireflies of the Smoky Mountains do.",
                       (0xC4FF38, 0x35609A), (("Meadow", (0xC4FF38, 0x35609A)), ("Blue ghosts", (0x5CC8FF, 0x4A4F9E)), ("Embers", (0xFF8A24, 0x7A4A62))), ("Fireflies", 8, 40, 28), seen=27.),
    "whale": Saver("The whale", "A whale longer than your monitor swims by. The rest of her glows on the wall, and when she comes back under your keys the small fish flee.",
                   "The sea shines where she stirs it, as real algae do, and the fish keep together and turn away from her by themselves.",
                   (0x1E8CFF, 0xFFC27A), (("Night sea", (0x1E8CFF, 0xFFC27A)), ("Milky sea", (0x2BFFC8, 0xE8F4FF)), ("Violet deep", (0x7A5CFF, 0x6CF0FF))), ("Small fish", 6, 22, 16), seen=7.),
    "train": Saver("The night train", "A lit train runs over your keys and up into a city that lives by the true hour, stops at the station, and goes on over the wall and below the desk, where the underground runs meanwhile.",
                   "The clock at the station, the sky, the windows that are still lit and the phase of the moon are those of now.",
                   (0xFFB65C, 0x3F6DFF, 0xFF2A1E), (("Lamplight", (0xFFB65C, 0x3F6DFF, 0xFF2A1E)), ("Neon", (0xFF6AD5, 0x6A48FF, 0x25E6FF)), ("Snow light", (0xFFE2B0, 0x6FA8FF, 0xFF3A2E))), ("Carriages", 2, 7, 5), seen=15.),
    "snow": Saver("Snow", "Snow heaps up on the lower edge of your monitor until it slides off, melts blue on the wall, and drips as light down through your keys.",
                  "The heap lies no steeper than real snow, falls by its weight, and its drops hold on, grow and let go as those on a window do.",
                  (0x4F9DFF, 0xFFA947, 0xF2F6FF), (("Lamp in the wood", (0x4F9DFF, 0xFFA947, 0xF2F6FF)), ("Northern", (0x35E0B0, 0xC77DFF, 0xE8FFF6)), ("Rose", (0xB48CFF, 0xFF7A8A, 0xFFF0F4))), ("Snowfall", 1, 5, 3)),
    "river": Saver("The river that runs upward", "Springs rise between your keys, run together and fall up through the monitor as a waterfall, and its mist drifts over the wall, now and then with a rainbow.",
                   "Only one sign is wrong in it: its weight pulls up. Each surge of the springs reaches the fall and the wall as much later as the water takes.",
                   (0x2FA8FF, 0xDCE8FF, 0x6E7A8C), (("Moonlight", (0x2FA8FF, 0xDCE8FF, 0x6E7A8C)), ("Glacier", (0x28F0D0, 0xE8FFF8, 0x7C8C88)), ("Lava", (0xFF4A12, 0xFFD9A0, 0x6B4A44))), ("Springs", 1, 5, 3), seen=20.),
    "lighthouse": Saver("The lighthouse", "A lighthouse stands in your monitor, and its beam leaves the picture: it runs over your wall and through your keys, and passing ships throw their shadows on the wall.",
                        "Every key and every piece of wall is lit at the moment in which the beam points at it from where the lamp stands.",
                        (0xFFDFA0, 0x3D74D8, 0xFF9A3C), (("Oil lamp", (0xFFDFA0, 0x3D74D8, 0xFF9A3C)), ("Arctic", (0xBFE8FF, 0x2FA88C, 0xFFC27A)), ("Red light", (0xFF4A2A, 0x5A5FC8, 0xFFD08A))), ("Ships", 1, 3, 2), seen=14.),
    "seed": Saver("The seed", "A seed sprouts at the key that you pressed last, climbs up your monitor and blossoms on the wall while its roots spread over your keys, and each day it comes back a little bigger.",
                  "It grows from its tip as plants do, and its sap runs as a pulse of light from the key to the blossoms on the wall. It is fully grown after 14 days.",
                  (0x5CFF6A, 0xFF5FA8, 0x8F7BFF), (("Night garden", (0x5CFF6A, 0xFF5FA8, 0x8F7BFF)), ("Citrus", (0xB6FF3C, 0xFF9A2E, 0xFFE45C)), ("Ice flower", (0x2CE6C8, 0x7CC8FF, 0xF0F4FF))), seen=36.),
    "lanterns": Saver("The lanterns", "Paper lanterns rise from a lake in your monitor, float out over its edge and stay on your wall, one after the other, until the whole room is full of them.",
                      "The lake goes on mirroring those that have left the picture, and your keys are its near water. When the room is full, all rise at once.",
                      (0xFF7A1A, 0xFFC04A, 0xFF3A5E), (("Festival", (0xFF7A1A, 0xFFC04A, 0xFF3A5E)), ("Moon colors", (0x4FA8FF, 0xC9B8FF, 0x35E0C0)), ("All colors", (0xFF3A4E, 0x3CE070, 0x5A6BFF))), ("Minutes until it is full", 5, 60, 30), fills=True, seen=560.),
    "dominoes": Saver("Dominoes", "Your last key tips over the first domino: the fall runs over the keys, through two thousand pieces on the monitor and on over the wall, and the last one is your key again.",
                      "Each light is a piece of the row and falls when its neighbor does, at one pace from the first key to the wall. What has fallen shows its other side, and that is a picture.",
                      (0xFF3D6E, 0xFFB02E, 0x1FA8FF), (("Carnival", (0xFF3D6E, 0xFFB02E, 0x1FA8FF)), ("Lagoon", (0x0A6CFF, 0x18E0B0, 0xF4FF8A)), ("Plum", (0x7A2CFF, 0xFF4FC0, 0xFFC08A))), seen=7.),
    OWN: Saver("Your own", "What you want goes the way that you want: over the keys, through the picture, over the wall.",
               "It is quicker where nothing can show it, and comes back exactly where it left.",
               (0xFFD27A, 0xFF4F6D), (("Ember", (0xFFD27A, 0xFF4F6D)), ("Ice", (0xDDF6FF, 0x2F8BFF)), ("Garden", (0xC8FF5A, 0x18C8A0)), ("Violet", (0xFFB0F0, 0x7A4CFF))), ("How many", 1, 8, 3),
               asks=(("what", "What moves", (("comet", "Comets"), ("butterfly", "Butterflies"), ("plane", "Paper planes"), ("lantern", "Lanterns"), ("bubble", "Soap bubbles"))),
                     ("way", "Its way", (("round", "Keys, picture, wall, and back"), ("back", "The same, the other way round"), ("up", "Up from the keys and away over the picture"),
                                         ("across", "From side to side"), ("wander", "Anywhere"))))),
}
USUAL = {"on": False, "saver": "marble", "minutes": 10, "battery": False, "screens": "all", "late": 0, "softly": False, "after": True, "sets": {}}
LIMITS = {"minutes": (1, 120), "late": (-150, 150)}   # of what the user says, in minutes and in milliseconds
SCREENS = "all", "main"
PACE = .4, 2.


def clean(raw):
    """("saver" of looks.json with everything in it that this version needs, whether it was fine). What it does not know stays."""
    if not isinstance(raw, dict):
        return dict(USUAL, sets={}), raw is None
    found = {**USUAL, **raw}
    for key, usual in USUAL.items():
        value = found[key]
        good = type(value) is type(usual) if not key in LIMITS else type(value) in (int, float) and math.isfinite(value)
        if key in LIMITS and good:
            found[key] = min(max(round(value), LIMITS[key][0]), LIMITS[key][1])
        elif not good or key == "saver" and value not in (*SAVERS, "any") or key == "screens" and value not in SCREENS:
            found[key] = {} if key == "sets" else usual
    found["sets"] = {name: settings(name, one) for name, one in found["sets"].items() if name in SAVERS and isinstance(one, dict)}
    return found, all(found[key] == raw[key] for key in USUAL if key in raw)


def settings(name, raw):
    """{"colors", "pace", "much"} of a saver, and what it asks besides, of whatever was saved."""
    saver, found = SAVERS[name], {}
    colors = raw.get("colors")
    if isinstance(colors, (list, tuple)) and len(colors) == len(saver.colors) and all(type(c) is int and 0 <= c <= 0xFFFFFF for c in colors):
        found["colors"] = list(colors)
    if type(raw.get("pace")) in (int, float) and math.isfinite(raw["pace"]):
        found["pace"] = min(max(float(raw["pace"]), PACE[0]), PACE[1])
    if saver.much and type(raw.get("much")) in (int, float) and math.isfinite(raw["much"]):
        found["much"] = min(max(round(raw["much"]), saver.much[1]), saver.much[2])
    found.update({key: raw[key] for key, _, choices in saver.asks if raw.get(key) in [name for name, _ in choices]})
    return found


def chapter(said):
    """Seconds of a world of the lights alone, before another one begins."""
    name = said.get("name")
    saver, set_ = SAVERS.get(name) or SAVERS["marble"], settings(name, said) if name in SAVERS else {}
    return CHAPTER if not saver.fills else (60. * set_.get("much", saver.much[3]) + 16) / set_.get("pace", 1.)


def show(name, data, seed=None):
    """What world() is told of this saver as the user set it. `data` is all of looks.json. "any" picks one."""
    chosen = data.get("saver") or USUAL
    dice = random.Random(seed)
    name = dice.choice([one for one in SAVERS if one != OWN]) if name not in SAVERS else name
    return {"name": name, "seed": dice.randrange(1 << 30) if seed is None else seed, **settings(name, (chosen.get("sets") or {}).get(name) or {})}


def today(name="", plays=False):
    """What a world may know of the day on which it begins: its number, the seconds since midnight, and for a seed how many days old it is. `plays`: that counts as one of its days."""
    now = datetime.datetime.now()
    found = {"day": now.toordinal(), "clock": now.hour * 3600 + now.minute * 60 + now.second}
    if name == "seed":
        from .seed import days
        with contextlib.suppress(OSError):
            found["days"] = days(found["day"], plays)
    return found


def world(said, stage):
    name = said.get("name")
    return importlib.import_module(f".{name if name in SAVERS else next(iter(SAVERS))}", __package__).World(stage, said)


def rgb(color):
    """Amounts of light of a color 0xRRGGBB."""
    return np.array([(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in ((color >> 16 & 255) / 255, (color >> 8 & 255) / 255, (color & 255) / 255)])


def wave(since):
    """How far a wave of light that answers a touch has come, in mm, and how strong it is so many seconds after it."""
    return since * WAVE, max(0., 1 - since / 1.8) if since >= 0 else 0.


class Base:
    """What all worlds have. Each says glows() or light(), and picture()."""
    def __init__(self, stage, said):
        saver = SAVERS.get(said.get("name")) or next(iter(SAVERS.values()))
        said = {**said, **settings(said.get("name") if said.get("name") in SAVERS else next(iter(SAVERS)), said)}
        self.stage, self.seed, self.pace = stage, int(said.get("seed", 0)), said.get("pace", 1.)
        self.colors = [rgb(c) for c in said.get("colors") or saver.colors]
        self.much = said.get("much", saver.much[3] if saver.much else 1)
        board = stage.board or (-100., 60., 100., 200.)
        self.hand = said.get("hand") or (board[0] + .43 * (board[2] - board[0]), (board[1] + board[3]) / 2)   # where the last key was, or where a right hand rests
        self.day, self.clock = said.get("day", 740000), said.get("clock", 21.5 * 3600)
        self.days = said.get("days", 7)
        self.said = said
        self.touched = said.get("wave")     # (x, y, z, seconds after the start) of a touch that it answers with a wave of light
        self.begin()

    def begin(self):
        """Work out what does not change."""

    def dice(self, *numbers):
        """Chances of their own for each act, or whatever these numbers name."""
        return random.Random(hash((self.seed, *numbers)) & 0xFFFFFFFFFFFF)

    def opened(self, t):
        """How far the world has come out of the dark, 0 to 1."""
        s = min(max(t / OPENS, 0.), 1.)
        return s * s * (3 - 2 * s)

    def glows(self, t):
        """[(x, y, z, how wide, red, green, blue), ...]: see stage.lit()."""
        return []

    def light(self, lamps, t):
        t = t * self.pace
        found = self.shine(lamps, t) * self.opened(t)
        if self.touched and len(lamps):
            far, much = wave(t / self.pace - self.touched[3])
            found = found + np.exp(-.5 * ((np.linalg.norm(lamps.seen - self.touched[:3], axis=1) - far) / 70) ** 2)[:, None] * much * .7
        most = found.max(axis=1, keepdims=True, initial=0.)
        return found / np.maximum(most, 1.) * np.clip((most - DARK) / DARK, 0, 1)  # too much light keeps its hue. Very little goes out: of so few steps an LED makes other colors

    def shine(self, lamps, t):
        return lit(lamps, self.glows(t))

    def picture(self, t):
        t = t * self.pace
        found = np.zeros((PLACES, 4), np.float32)
        rows = self.draw(t)
        for i, row in enumerate(rows[:PLACES]):
            found[i, :len(row)] = row
        return found

    def busy(self, t):
        """Whether the picture has something to look at now, seconds after the start. For tests/saver_check.py."""
        return True

    def draw(self, t):
        """[(up to four numbers), ...] as its shader takes them."""
        return []


class Acts:
    """What happens one act after the other: `make(number, the act before or None)` gives one with `.long`, its seconds. The one after the present is made ahead on a thread of its own, so that no picture waits for it."""
    def __init__(self, make, ahead=True):
        self.make, self.kept, self.ahead, self.lock, self.maker = make, [], ahead, threading.Lock(), None   # kept: [(its number, when it begins, the act), ...] in order

    def at(self, t):
        """(the act, seconds since it began, its number)."""
        t = max(t, 0.)
        if not self.kept or t < self.kept[0][1]:
            self.kept = [(0, 0., self.make(0, None))]
        for number, begins, act in self.kept:
            if t < begins + act.long:
                break
        while t >= begins + act.long:
            begins, number, act = self._next(number, begins, act)
        if self.ahead and number == self.kept[-1][0] and not self.maker:
            self.maker = threading.Thread(target=self._next, args=(number, begins, act), daemon=True)
            self.maker.start()
        return act, t - begins, number

    def _next(self, number, begins, act):
        with self.lock:
            if self.kept[-1][0] <= number:
                self.kept = [*self.kept[-2:], (number + 1, begins + act.long, self.make(number + 1, act))]  # the one before too: a light that is late still shows it
            self.maker = None
            number, begins, act = next(one for one in self.kept if one[0] == number + 1)
        return begins, number, act


__all__ = ["SAVERS", "Base", "Acts", "Lamps", "Stage", "clean", "lit", "rgb", "settings", "show", "stage_", "world"]
