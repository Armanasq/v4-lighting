"""What the user says about a strip before it is lit, or later from the list of what was added. It is only kept here until all is said: adding.py
then gives it to the helper of the network lights or writes it to looks.json. The page SetUp.qml shows it, in three steps.

What the controller told stands beside it under its own source. Nothing is filled in as if the user had said it, but for what follows from a
chip that they have named, which they see and can change. Of the numbers of its LEDs and its supply they can say that they do not know them: then what is usual says
where each light is, and what such a strip takes at most says how bright it may be, see power.careful().
"""
import copy
import math
import re

from PySide6.QtGui import QGuiApplication

from ..core import ambient, desk, looks, places, room, scene, segments
from ..devices import power
from ..engine import samples
from . import placing
from .desk import CORNERS, SIDES, measure, plain, read
from .profiles import layers_of

LIES = {**{key: places.NAMES[key] for key in places.DESK}, "free": "Elsewhere", "": "Later", "keep": "As it lies now"}
EDGES = {"faces": "under", "under": "under", "desk": "desk"}  # those of desk.EDGES
STEPS = ("lies", "monitor", "screen", "corner", "wall"), ("length", "chipset", "leds", "count", "chip"), ("volts", "amps", "watts", "plug", "order")  # what is asked in each
USUAL = 60  # LEDs on each metre where nobody knows how many: the most usual
BEYOND = "Beyond the Screen"  # the ready-made profile that lights the wall behind a monitor
INCHES = 10, 100  # across a monitor
WAYS = "up", "to the right", "down", "to the left"  # from each of segments.CORNERS clockwise, as seen from the front
COLORS = {"R": "red", "G": "green", "B": "blue"}
ORDERS = {", ".join(COLORS[one] for one in order).capitalize(): order for order in ("RGB", "RBG", "GRB", "GBR", "BRG", "BGR")}  # {what was seen: how base.ORDERS calls it}
UNKNOWN = "I don't know"
SHORT = 100  # mm: more likely metres that were typed as centimetres
INSIDE = 60  # mm from the edge of a monitor: a strip on its back is not farther inside than that


def lying(data, id):
    """Its entry on the desk of now, or None."""
    return next((e for e in data["desk"]["arrangements"][data["desk"]["current"]]["devices"] if e["id"] == id), None)


def wall_lit(bridge, id):
    """Whether this strip shows an effect of the screen already."""
    look = (bridge._shown().get(id) or (None,))[0]
    return any(layer["pattern"] == "screen" for layer in (look or {"layers": []})["layers"])


def light_wall(bridge, id):
    """The ready-made profile for the wall on this strip alone, as one step."""
    sample = next(one for one in samples.SAMPLES if one["name"] == BEYOND)

    def change(data):
        before, taken = data["devices"].get(id, looks.SHOWN)["look"], looks.add(data, BEYOND, layers_of(sample), sample["category"])
        looks.find(data, taken)["tried"] = True  # only the copy for the strip stays
        looks.set_device(data, id, mode="own", look=looks.for_devices(data, taken, "strip"))
        looks.tidy(data, taken), looks.tidy(data, before)
    return bridge._edit(f"{BEYOND} on {bridge.name(id)}", change)


def monitors(data):
    """[(label, what desk.behind_screen() takes of it)] of those in the room, and of those that are connected now and tell their size."""
    found = [(f"{one['name']}, in the room", {key: value for key, value in one.items() if key != "name"}) for one in room.screens(data)]
    for one in QGuiApplication.screens():
        wide, high = sorted((one.physicalSize().width(), one.physicalSize().height()), reverse=True)
        if segments.SCREENS[0] <= high <= wide <= segments.SCREENS[1]:
            found.append((f"{one.model() or one.name()}, {math.hypot(wide, high) / 25.4:.0f} inch", {"size": [wide, high]}))
    return found


class Plan:
    def __init__(self, bridge, one, new, strip=None, at=None):
        """`one`: the strip as manage.py shows a light. `strip`: for one on a serial port its entry in looks.json, and `at` its place in their list."""
        self.bridge, self.one, self.id, self.new, self.strip, self.at = bridge, one, one["id"], new, strip, at
        self.called = self.name = (bridge.named(self.id) or one["name"]) if new else bridge.name(self.id)
        self.supply = dict(one.get("supply") or {})
        entry = lying(bridge.store.data, self.id)
        self.length = (entry or {}).get("length") or (one["length"] if one.get("measured") else None)
        self.leds, self.per = one.get("density"), "metre"  # per metre or in all
        self.chip, self.unit = one.get("spacing"), "leds"  # how much one chip lights: LEDs, or a length
        if self.chip:
            many = self.chip * (self.leds or 0) / 1000
            self.chip, self.unit = (round(many), "leds") if round(many) and abs(many - round(many)) < .02 else (self.chip, "size")
        self.chipset, self.order = one.get("chipset"), one.get("order") or "RGB"
        self.tested, self.seen = self.order, ""  # the order of colors that the last test had, and what was seen then
        self.lies, self.corner, self.clockwise = None if new and not entry else "keep" if entry else "", desk.CORNERS[0], True
        self.place = {}  # a ready-made one, see placing.py: what was said about it
        self.behind, self.guessed = {}, False  # of the monitor, as desk.behind_screen() takes it; and whether the length is only once around that
        self.wall, self.wall_color = segments.WALL, segments.WHITE
        if screen := (entry or {}).get("screen"):
            self.lies, self.corner, self.clockwise, self.wall, self.wall_color = "screen", screen["corner"], screen["clockwise"], screen["wall"], screen["wall_color"]
            self.behind, self.length = {"size": screen["size"]}, self.length or desk.measured(entry)
        elif wall := (entry or {}).get("wall"):
            self.wall, self.wall_color = wall
        self.dropped = ""  # what the last said() left out, in words
        self.unsure = {*power.guesses(one)}  # of power.GUESSED: said not to be known
        if not new and self.chip and "chip" in self.unsure:
            self.chip = None  # what was taken for it
        self.before = self.length, self.density()
        self.step, self.errors, self.look = 0, {}, ["", 0]  # which of STEPS, {key: what is wrong with that answer}, and the field that wants the keyboard, with a count

    def density(self):
        """LEDs per metre, or None as long as nobody said so."""
        return self.leds if self.per == "metre" or not self.leds else self.length and 1000 * self.leds / self.length

    def spacing(self):
        """The millimetres that one chip lights, or None. Where its user does not know them, what is usual for such a strip."""
        if self.chip and self.unit == "size":
            return self.chip
        density = self.density() or (USUAL if "leds" in self.unsure else None)
        if not self.chip and "chip" in self.unsure and density and density >= power.COB:
            return 50.
        chip = self.chip or ((power.CHIPS[self.chipset][1] if self.chipset else 3 if self.supply.get("volts") in (12, 24) else 1) if "chip" in self.unsure else None)
        return chip and density and 1000 * chip / density

    def tell(self, key, text):
        """One answer, "?" for one that its user does not know. What is wrong with it goes to `errors`; the old one stays then."""
        self.errors.pop(key, None)
        try:
            if key in power.GUESSED and text == "?":
                self.unsure.add(key)
                if key in ("leds", "chip"):
                    setattr(self, key, None)
                else:
                    self.supply = {one: value for one, value in self.supply.items() if one != key and (one, key) != ("sure", "amps")}
            else:
                self._tell(key, text)
                self.unsure -= {key} if text.strip() else set()
                self.unsure -= {"leds"} if key == "count" and self.leds else set()
        except ValueError as error:
            self.errors[key] = str(error)
            return
        for one in {*self.errors}:  # it may be right by this answer
            if self.gap(one)[0] != one:
                del self.errors[one]
        self.unsure -= {"chip"} if self.chip else set()  # a chip that was named says it too
        found, wrong = self.gap(key)
        if found == key and self.known(key):  # it does not go with the rest
            self.errors[key] = wrong

    def known(self, key):
        return key in self.unsure or bool({"length": self.length, "leds": self.leds, "chip": self.chip, "volts": self.supply.get("volts"), "amps": self.supply.get("amps")}.get(key, True))

    def left(self, key):
        """The field was left empty."""
        found, text = self.gap(key)
        if not self.known(key) and found == key:
            self.errors[key] = text

    def go(self, step):
        """To this step, or to the first one before it in which something is missing: that is said beside its field. Returns whether it came there."""
        found, text = self.gap()
        at = next((n for n, keys in enumerate(STEPS) if found in keys), len(STEPS))
        self.step = min(step, at, len(STEPS) - 1)
        if step > at:
            self.errors[found], self.look = text, [found, self.look[1] + 1]
        return step <= at

    def _tell(self, key, text):
        unit = self.bridge.store.data["desk"]["unit"]
        numbers = {"length": (*desk.LENGTHS, unit), "wall": (*segments.WALLS, unit), "count": (1, 40000, ""), "leds": (1, 2000 if self.per == "metre" else 40000, ""), "chip": (1, 1000, unit if self.unit == "size" else ""), "screen": (*INCHES, "")}
        if key in numbers:
            low, high, unit = numbers[key]
            value = read(text, unit) if text.strip() else None
            if text.strip() and (value is None or not low <= value <= high):
                raise ValueError(f"Enter {measure(low, unit)} to {measure(high, unit)} {unit}" if unit else f"Enter {low} to {high}")
            if key == "wall" and value is None:
                raise ValueError("Enter how far the wall is from the strip")
            if key == "screen":
                self.behind = {"size": [round(side, 1) for side in segments.screen(value)]} if value else {}
            elif key == "count":
                self.length, self.guessed = value and self.density() and 1000 * value / self.density(), False
            else:
                setattr(self, key, value)
            self.guessed = self.guessed and key != "length"
            self._around()
        elif key == "monitor":
            self.behind = next((one for label, one in monitors(self.bridge.store.data) if label == text), self.behind)
            self._around()
        elif key == "wall_color" and re.fullmatch("#[0-9a-fA-F]{6}", text):
            self.wall_color = int(text[1:], 16)
        elif key in power.ANSWERS:
            self.supply = self.bridge.fed(self.supply, key, text)
            self.errors.pop("amps" if key == "sure" else key, None)
        elif key == "name":
            self.name = desk.tidy_name(text) or self.one["name"]
        elif key == "chipset":
            self.chipset = text if text in power.CHIPS else None
            if self.chipset and self.chip is None and "leds" in self.one["asks"]:  # not the volts: those are on the label of the supply, and a wrong one destroys the strip
                self.chip, self.unit = power.CHIPS[text][1], "leds"
        elif key == "seen" and text in ORDERS:  # each byte lights what was seen when the test sent it alone
            self.seen, self.order = text, "".join(ORDERS[text]["RGB".index(color)] for color in self.tested)
        elif key == "per" and text != self.per:
            self.per, self.leds = text, None
        elif key == "in" and text != self.unit:
            self.unit, self.chip = text, None
        elif key == "lies" and text in LIES:
            if (text == "screen") != (self.lies == "screen"):
                self.corner, self.clockwise = ("bottom right", False) if text == "screen" else (desk.CORNERS[0], True)
            self.lies, self.place = text, {}
            self._around()
        elif key == "lies" and text != self.lies and (text in places.KINDS or text in self._own()):
            self.lies, self.place = text, placing.fresh(self.bridge.store.data, text) if text in places.KINDS else {}
            self._around()
        elif key == "lies" and text != self.lies:
            raise ValueError(self._gone(text))
        elif key.startswith("at:") and self.place:
            if not (found := placing.told(self.bridge.store.data, self.place, key.removeprefix("at:"), text, unit)):
                raise ValueError("Enter a number")
            self.place = found[0]
            if found[1]:
                raise ValueError(found[1])
        elif key == "corner" and text.lower() in self.corners():
            self.corner = self.corners()[text.lower()]
        elif key == "clockwise":
            self.clockwise = text == "yes"

    def corners(self):
        """{as it is shown, in small letters: as it is saved}."""
        return {corner: corner for corner in segments.CORNERS} if self.lies == "screen" else {label.lower(): name for name, label in CORNERS.items()}

    def _own(self):
        """{its card: how a strip lies there} of the places that the user made."""
        return {placing.OWN + name: way for name, way in self.bridge.store.data.get("places", {}).items()}

    @staticmethod
    def _gone(key):
        return f"There is no place named {key.removeprefix(placing.OWN)} any more. Choose another one"

    def _around(self):
        """Nobody has to type a length behind a monitor: it is once around it, until its user corrects that or the number of LEDs."""
        if self.lies != "screen":
            self.length, self.guessed = None if self.guessed else self.length, False
        elif self.behind and (self.length is None or self.guessed):
            self.length, self.guessed = float(round(2 * sum(self.behind["size"]))), True

    def lights(self):
        """How many it has as far as it is known: LEDs, or where a strip for 12 or 24 V has them close together, its chips. 0 if nobody knows."""
        if "leds" not in self.one["asks"]:
            return self.one.get("count") or 0
        each = self.density() and 1000 / self.density() if self.supply.get("volts") == 5 or not self.spacing() else self.spacing()
        return self.length / each if self.length and each else 0

    def doubt(self):
        """(what is odd about its length, the mm that it probably is, whether it can't be at all), or None."""
        if not self.length:
            return None
        unit, lights, around = self.bridge.store.data["desk"]["unit"], self.lights(), 2 * sum(self.behind["size"]) if self.lies == "screen" and self.behind else 0
        typed, probably = f"{measure(self.length, unit)} {unit}", power.likely(self.length, lights, around)
        crowded = 1000 * lights / self.length > power.CROWD
        if not probably and self.length < SHORT and "leds" in self.one["asks"]:
            probably = 100 * self.length
        if not probably:
            return None
        said = (f"{lights:.0f} lights on {typed} cannot be." if crowded else f"{typed} is much less than once around that monitor." if around else f"{typed} is very short for a strip.")
        return f"{said} Is it {measure(probably, unit)} {unit}?", probably, crowded

    def missing(self, tested=False):
        """What stops it from being lit, or "". The helper checks all of it again. `tested`: only for the test of its colors."""
        return self.gap(tested=tested)[1]

    def gap(self, first="", tested=False):
        """(the first answer that is missing or can't be, why), or ("", ""). `first`: this one before the others."""
        spacing, density, asks = self.spacing(), self.density(), self.one["asks"]
        found = {}
        if not tested and self.lies is None:
            found["lies"] = "Choose where it lies, or Later"
        elif not tested and self.lies not in LIES and self.lies not in places.KINDS and self.lies not in self._own():  # deleted since it was chosen
            found["lies"] = self._gone(self.lies)
        elif not tested and self.lies == "screen" and not self.behind:
            found["screen"] = "Choose the monitor or enter its size"
        if not self.length:
            found["length"] = "Enter how long the strip is"
        elif (doubt := self.doubt()) and doubt[2]:
            found["length"] = doubt[0]
        if {"leds", "chipset"} <= {*asks}:  # who chose no chip can't know these. The helper wants them where both are asked
            if not self.known("leds") and not (self.chip and self.unit == "size"):
                found["leds"] = "Enter how many LEDs it has, or say that you don't know"
            if not self.known("chip"):
                found["chip"] = "Enter how many LEDs one chip lights, or say that you don't know"
        elif self.chip and not spacing:
            found["leds"] = "Enter how many LEDs it has, or say that you don't know"
        if self.length and "length" not in found and (spacing and not 1 <= spacing <= min(1000, self.length) or density and not 1 <= density <= 2000):
            found["leds" if self.leds else "chip"] = "The LEDs do not fit this length. Look at both numbers again"
        if "supply" in asks and not self.known("volts"):
            found["volts"] = "Choose the volts of the supply. They are on its label"
        elif wrong := power.clash(self.chipset, self.supply.get("volts")):
            found["volts"] = wrong
        if "supply" in asks and not self.known("amps"):
            found["amps"] = "Enter the amperes from the label of the supply, or say that you don't know"
        order = [first, *(key for keys in STEPS for key in keys)]
        return next(((key, found[key]) for key in order if key in found), ("", ""))

    def said(self):
        """For setup() of manage.py: only what is known. At 5 V nobody is asked for watts, so those from before that do not count go, and nothing else changes by that."""
        density, fed = self.density(), self.fed()
        watts = self.supply.get("watts") if self.supply.get("volts") == 5 and fed and fed.white is None else None
        self.dropped = f" The {watts:g} W per metre are gone: they did not count, as at 5 V the LEDs are counted." if watts else ""
        said = {"length": round(self.length), "density": density and round(density), "spacing": self.spacing(), "chipset": self.chipset, "order": self.order if self.order != "RGB" else None, **self.supply}
        if self.unsure:
            said["guess"] = [key for key in power.GUESSED if key in self.unsure]
        return {key: value for key, value in said.items() if value is not None and not (watts and key == "watts")}

    def fed(self):
        """What feeds it as far as it is known, by the same rule that dims the strip, or None as long as something for it is missing."""
        volts, spacing, density = self.supply.get("volts"), self.spacing(), self.density()
        zone = "leds" in self.one["asks"]
        count = (density and self.length and self.length * density / 1000 if volts == 5 and "leds" not in self.unsure else spacing and self.length and self.length / spacing) if zone else self.one.get("count")
        if not self.known("volts") or not count or power.clash(self.chipset, volts):
            return None
        entry, guessed = {**self.supply, "length": self.length or 0, "density": density if zone else None, "chipset": self.chipset, "guess": [*self.unsure]}, ""
        if zone and self.unsure:
            entry, count, guessed = power.careful(entry, min(1000, max(2, round(count))), self.length)
        return power.Supply(entry, round(count), power.STRIP, guessed=guessed)

    def _taken(self):
        """What is taken for the numbers of its LEDs that its user does not know, so that each light has a place."""
        if not self.unsure & {"leds", "chip"} or not self.spacing():
            return ""
        chip = max(1, round(self.spacing() * (self.density() or USUAL) / 1000))
        return f"{USUAL} LEDs per metre" * ("leds" in self.unsure) + " and " * ({"leds", "chip"} <= self.unsure) + f"{chip} for each chip" * ("chip" in self.unsure) + (
            " are taken to work out where each light is. If only a part of the strip is lit, or the picture on it is cut off, that is wrong: change it here then.")

    def laid(self, now):
        """(the strip, its entry on the desk `now`) as it was said to lie, or None if that comes later or not enough is known."""
        old = next((e for e in now["devices"] if e["id"] == self.id), None)
        if not self.length or not self.lies or self.lies == "keep" and not old or self.lies == "screen" and not self.behind:
            return None
        device = scene.Device(self.id, self.name, "strip", self.one["length"], 10., 1, 1, ())
        entry = {"id": self.id, "x": 0, "y": 0, "angle": 0 if self.clockwise else 180, "on": (old or {}).get("on", True), "length": round(self.length, 2)}
        if self.lies == "keep":
            entry = copy.deepcopy(old)
            if entry.get("length") != round(self.length, 2):
                desk.set_length(now, device, entry, self.length)
        elif self.lies == "screen":
            self._lay_behind(now, device, entry, old or {})
        elif self.lies in self._own():
            desk.take_place(now, device, entry, self._own()[self.lies])
        elif self.lies in EDGES:
            desk.lay(now, device, entry, {"edge": EDGES[self.lies], "clockwise": self.clockwise, "start": [self.corner, 0], **({"faces": ["back"] if self.lies == "faces" else []} if self.lies != "desk" else {})})
        if self.place:  # room.lay() gives it its points
            entry["place"] = dict(self.place)
        if old:
            desk.remember(old, entry)
        if (places.lights_wall(self.place) if self.place else desk.at_wall(entry)) and ("wall" in entry or (self.wall, self.wall_color) != (segments.WALL, segments.WHITE)):
            entry["wall"] = [self.wall, self.wall_color]
        return device, entry

    def _lay_behind(self, now, device, entry, old):
        """The strip closes around the back of the monitor, so how far from the edge it runs follows from its length: the shorter, the farther inside."""
        said = {"corner": self.corner, "clockwise": self.clockwise, "wall": self.wall, "wall_color": self.wall_color}
        if screen := old.get("screen"):
            entry.update({**copy.deepcopy(old), "length": entry["length"]})
            entry["screen"].update(said)
            if self.behind["size"] == screen["size"] and self.length == desk.measured(old):
                return
        inset = max(0, (2 * sum(self.behind["size"]) - self.length) / 8)
        inset = inset if inset <= INSIDE and old.get("screen", {}).get("sides", 4) == 4 else 20
        if old.get("screen"):
            entry["screen"].update(size=list(self.behind["size"]), inset=inset)
        else:
            desk.take_way(entry, desk.behind_screen(now, device, inset=inset, **said, **self.behind))

    def save(self, more=None):
        """Its name and its place in looks.json, as one step. `more`: another change of that file that belongs to it. Returns whether that worked."""
        def change(data):
            if more:
                more(data)
            if self.name != self.called and not (self.strip and self.new):  # a new one on a serial port has its name in its own entry
                looks.set_device(data, self.id, name=self.name)
                if self.name == self.one["name"]:
                    del data["devices"][self.id]["name"]
            now = data["desk"]["arrangements"][data["desk"]["current"]]
            if laid := self.laid(now):
                at = next((at for at, e in enumerate(now["devices"]) if e["id"] == self.id), len(now["devices"]))
                now["devices"][at:at + 1] = [laid[1]]
                if self.lies != "keep":
                    room.release(data, self.id)
                if self.place:
                    room.lay(data, laid[1], self.place)
        tried = copy.deepcopy(self.bridge.store.data)
        change(tried)
        return tried == self.bridge.store.data or self.bridge._edit(f"Set up {self.name}", change)

    def shown(self, busy):
        """All of it for the page, as texts to show and to type."""
        data, one, chip = self.bridge.store.data, self.one, power.CHIPS.get(self.chipset)
        unit, now = data["desk"]["unit"], copy.deepcopy(data["desk"]["arrangements"][data["desk"]["current"]])
        spacing, density, line = self.spacing(), self.density(), []
        sums = [f"{self.length * density / 1000:.0f} LEDs" if self.per == "metre" else f"{density:.0f} LEDs per metre"] if self.length and density else []
        sums += [f"{self.length / spacing:.0f} chips"] if self.length and spacing else []
        doubt, fed = self.doubt(), self.fed()
        laid, edge, back = self.laid(now), self.lies in EDGES, self.lies == "screen"
        if laid and back:  # from the front
            line = [[x, -z] for x, _, z in segments.behind(laid[1]["screen"])["points"]]
        elif laid and (edge or self.lies in ("free", "keep")):
            tips = desk.ends(now, *laid)
            line = [[at["x"], at["y"]] for at in (tips["start"], *desk.way(now, *laid), tips["end"])]
        walled = "screen" if back else places.lights_wall(self.place) if self.place else desk.at_wall(laid[1]) if laid else "back" if self.lies in ("faces", "desk") else ""
        front = placing.seen(data, self.place, unit, self.length, round(self.lights())) if self.place else {}
        side = (segments if back else desk).CORNERS.index(self.corner)
        first = side if self.clockwise else side - 1  # the side along which it runs first
        wide, high = self.behind.get("size", (0, 0))
        up = laid[1]["screen"]["z"] if laid and back else 0
        middle = -now["depth"] / 2
        told = next((value for name, value, *_ in one["facts"] if name == "Color order"), "")
        return {"id": self.id, "new": self.new, "at": "serial" if self.strip else "network", "busy": busy, "name": self.name, "called": self.called, "unit": unit,
                "step": self.step, "errors": {**self.errors}, "look": self.look[0], "looks": self.look[1], "unsure": [*self.unsure], "same": f"{measure(ambient.FINEST / ambient.SPOT, unit)} {unit}",
                "taken": self._taken(), "facts": [{"name": name, "value": value, "source": "".join(source)} for name, value, *source in one["facts"] if name not in ("Name", "Length", "Colors are sent as") and value != "not reported" and source != ["entered by you"]],
                "asks": one["asks"], "length": measure(self.length, unit) if self.length else "",
                "leds": plain(self.leds, 1) if self.leds else "", "per": self.per, "chip": "" if not self.chip else measure(self.chip, unit) if self.unit == "size" else plain(self.chip, 0), "in": self.unit,
                "sums": ", ".join(sums), "doubt": {"text": doubt[0], "length": f"{measure(doubt[1], unit)} {unit}", "say": f"{measure(doubt[1], unit)} {unit}"} if doubt else {}, "chipset": self.chipset or UNKNOWN, "chipsets": [*power.CHIPS, UNKNOWN],
                "chipSays": "" if not chip else f"Made for {' or '.join(map(str, sorted(chip[0])))} V" + (". More than that destroys it" if len(chip[0]) == 1 else ", so look at the label of the strip"),
                "clash": power.clash(self.chipset, self.supply.get("volts")), "white": fed.tells() if fed else "",
                "order": self.order, "seen": self.seen or "Choose what you saw", "orders": list(ORDERS), "tests": not (self.strip and self.new),
                "orderSays": f"The controller says {told}" + (f", the data sheet of a {self.chipset} {chip[2]}. What you see decides." if chip and chip[2] else ".") if told else "",
                "feeds": {} if "supply" not in one["asks"] else {**{key: f"{self.supply[key]:g}" if key in self.supply else "" for key in power.ASKS},
                                                                 "plug": {True: "yes", False: "no"}.get(self.supply.get("plug"), ""), "length": self.length or 0, "strip": True, **self.bridge.follows(fed.tells() if fed else "", fed.odd if fed else (), self.supply)},
                "lies": "?" if self.lies is None else self.lies, "places": [{"name": key, "label": label} for key, label in LIES.items() if key != "keep" or lying(data, self.id)]
                + ([{"name": self.lies, "label": places.NAMES.get(self.lies) or self.lies.removeprefix(placing.OWN)}] if self.lies and self.lies not in LIES else []),
                "front": front, "fields": placing.fields(data, self.place, unit) if self.place else [], "note": placing.unsure(data, self.place) if self.place else "",
                "needs": f"It needs {measure(front['long'], unit)} {unit} of strip. {placing.trouble(front['off'], lambda mm: f'{measure(mm, unit)} {unit}', segments.slack(self.length or 0, self.lights()))}".strip() if front else "",
                "edge": edge, "behind": back, "screen": plain(math.hypot(wide, high) / 25.4, 1) if wide else "", "guessed": self.guessed,
                "monitors": [label for label, _ in monitors(data)], "monitor": next((label for label, one in monitors(data) if one == self.behind), "Another one"),
                "walled": walled, "wall": measure(self.wall, unit), "wallColor": f"#{self.wall_color:06X}",
                "count": plain(self.length * density / 1000, 0) if self.length and density else "", "last": bool(one.get("runs")) and "leds" in one["asks"],
                "unsaved": not self.new and self.before != (self.length, self.density()),
                "corner": next(label for label, name in self.corners().items() if name == self.corner).capitalize(), "corners": [label.capitalize() for label in self.corners()], "clockwise": "yes" if self.clockwise else "no",
                "way": f"It runs along {SIDES[first]} first." if edge else f"Seen from the front it runs {WAYS[side if self.clockwise else (side + 1) % 4]} first." if back else "",
                "line": line, "desk": [now["width"], now["depth"]],
                "box": [-wide / 2, -up - high, wide / 2, -up] if back else [-now["width"] / 2, middle, now["width"] / 2, -middle]}
