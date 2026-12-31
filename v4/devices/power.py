"""How bright a strip may be on the power supply that its user chose. It helps against a supply that is too small, from what they say and an
estimate of what the colors take. It measures nothing, so a fuse or a supply that switches itself off is still needed.

Nobody but the user knows that supply, so the answers are in the entry of the strip, and what is missing counts as little:

    "volts": 12, "amps": 5     from the label of the supply
    "watts": 10                for each metre of the strip, as its seller prints it. Nobody has to know it, as the LEDs tell the most that a strip takes. It counts
                               only with a length that somebody measured, and only if strips like this can take so little
    "sure": 5                  the amperes that the user has confirmed, after they were asked because so many are unusual for this strip
    "plug": false              whether the current goes through the small plug of the controller. JST rates it for 3 A

A plug of a mainboard or hub is limited by the C driver, see hl_feed() in native/hid_light.h. Finished products have a supply that fits.
"""
import time

SHARE = .8          # of what a supply can give, as for anything that is on for hours
PLUG = 3000         # mA through the small plug, or where nobody says
USB, STRIP = .5, .85  # amperes if nobody says: of a USB 2.0 port, and what WLED assumes
COLOR = 20          # mA of one color of a light at full
RISE = 4            # steps of 255 that a strip may get brighter with each frame, so that it does not pump
HOLD = 10           # seconds that a strip counts as dimmed after the last frame that was
PLAIN = bytes(range(256))
_DIM = [bytes(value * step // 255 for value in range(256)) for step in range(256)]
CROWD = 500         # lights a metre that no strip has. More follow only from a wrong length, such as 5 cm for 5 m, which would make it look harmless
VOLTS = 5, 12, 24
COB = 300           # LEDs on a metre from which they are one unbroken line of light. A chip of such a strip can take more than its 20 mA for each color
DOUBTED = 3000      # mA that count until amperes that do not fit the strip are confirmed: far from nothing, and less than most supplies for metres of a strip give
MUCH = 1.5          # times what a strip takes in full white: a supply is rarely larger
DENSE = 144         # LEDs on a metre of a 5 V strip if nobody says: the most that are usual, so that it is never taken for less than it is
# LED chips as sellers name them: the volts of strips with them, the usual one first; how many LEDs one chip usually lights; and the order in which its
# data sheet wants the colors, where that is sure. This only fills in answers that the user sees and can change, but for the volts, see clash()
CHIPS = {"WS2812B": ((5,), 1, "GRB"), "WS2813": ((5,), 1, "GRB"), "SK6812": ((5,), 1, "GRB"), "APA102": ((5,), 1, "BGR"), "WS2815": ((12,), 1, ""), "WS2811": ((12, 24, 5), 3, "RGB")}
ANSWERS = "volts", "amps", "watts", "plug", "sure"
GUESSED = "leds", "chip", "volts", "amps"  # what a user can say not to know when a strip is set up: "guess" in its entry has those. The most that such a strip takes counts then, see careful()
ASKS = {"volts": VOLTS, "amps": (.1, 100), "watts": (.5, 100)}  # what each answer can be: one of these, or from one to the other


def checked(entry):
    """The answers in an entry that make sense. Anyone may have edited the file."""
    found = {}
    for key, allowed in ASKS.items():
        value = entry.get(key)
        if type(value) in (int, float) and (value in allowed if key == "volts" else allowed[0] <= value <= allowed[1]):
            found[key] = value
    if type(entry.get("plug")) is bool:
        found["plug"] = entry["plug"]
    if found.get("amps") and entry.get("sure") == found["amps"]:
        found["sure"] = found["amps"]
    return found


def guesses(entry):
    """What its user does not know, of GUESSED. Anyone may have edited the file."""
    raw = entry.get("guess")
    return tuple(key for key in GUESSED if key in raw) if isinstance(raw, (list, tuple)) else ()


def careful(entry, zone, long):
    """(the entry, its lights that take 20 mA for each color, what is only taken for it, in words) of a strip whose controller does not know its LEDs. `zone`: the
    chips that get colors, `long`: mm. At 5 V each LED takes its current, however many of them one chip lights, and never fewer than the chips count: the length may be wrong."""
    volts, density, unsure = entry.get("volts"), entry.get("density"), guesses(entry)
    if volts == 5 or not volts and "volts" in unsure:
        count = max(zone, round(long * (density or DENSE) / 1000))
        words = [f"{DENSE} LEDs on each metre are counted until you say how many there are"] if not density and count > zone else []
        return entry, count, ", and ".join(([] if volts else ["it counts as a strip for 5 V, which takes the most amperes, until you say its volts"]) + words)
    if volts and not density and "leds" in unsure:
        return {**entry, "density": COB}, zone, f"{usual(volts, COB, 0)[1]} W for each metre are counted, as the strongest strips take, until you say how many LEDs there are"
    if volts and density and density < COB and "chip" in unsure:
        return entry, max(zone, round(long * density / 1000)), "each LED is counted as a chip of its own until you say how many of them one chip lights"
    return entry, zone, ""


def clash(chipset, volts):
    """Why a strip with these chips must not be on this supply, or "" if it may or one of the two is not known. The controller passes the volts on as they are."""
    needs = CHIPS[chipset][0] if isinstance(chipset, str) and chipset in CHIPS else ()
    if not needs or not volts or volts in needs:
        return ""
    return (f"A {chipset} strip is made for {needs[0]} V. {volts:g} V would destroy it: take it off this supply before anything else" if volts > needs[0] else
            f"A {chipset} strip is made for {needs[0]} V. With {volts:g} V it stays dark or shows wrong colors")


def likely(length, count, around=0):
    """None if so many lights can lie on so many mm, else the length that it probably is. `around`: the way around the monitor that the strip is behind."""
    if 1000 * count / length <= CROWD and length >= around / 2:
        return None
    return around or next((length * times for times in (10, 100) for dense in (30, 60, 96, 144) if abs(1000 * count / (length * times) / dense - 1) < .05), 1000 * count / 60)


def usual(volts, density, pieces):
    """(lowest, highest) watts that a metre of such a strip takes in full white, as measured by others or sold, see docs/dev/DESIGN.md. `density`: its LEDs a metre, or
    None. `pieces`: its lights a metre, which are single LEDs at 5 V and else what one chip lights. No strip with single LEDs has fewer than 30."""
    if volts == 5:
        return .08 * pieces, 100
    if density:
        return (8, 21) if density >= COB else (.15 * density, .35 * density)
    return (.4 if pieces < 30 else .15) * pieces, 1.1 * pieces


class Supply:
    """What feeds one strip. `count`: its lights that take 20 mA for each color, or groups of them in a row. `usual_`: its amperes if nobody says.
    `curve`: what the driver makes of a byte before it sends it. `guessed`: what is only taken for it, as careful() says it.
    Beside the answers the entry may have "density" and "chipset"."""
    def __init__(self, entry, count, usual_, curve=PLAIN, guessed=""):
        self.said, self.curve, self.guessed = checked(entry), curve, guessed
        volts, amps, watts, density = self.said.get("volts"), self.said.get("amps"), self.said.get("watts"), entry.get("density")
        self.dark = count * (1 if (volts or (12 if "zone" in entry else 5)) == 5 else 2)
        self.count, self.each, self.color, self.odd = count, volts == 5, COLOR, []
        long = entry.get("length", 0) / 1000
        long = long if long and count / long <= CROWD else 0
        if volts in (12, 24) and density and density >= COB and long:
            self.color = max(COLOR, (1000 * usual(volts, density, 0)[1] * long / volts - self.dark) / 3 / count)
        self.white = max(self.dark, 1000 * watts * long / volts) if volts and watts and long else None
        if self.white is not None:
            least, most = usual(volts, density, count / long)
            if watts < least:
                self.white = None
                self.odd.append(("watts", f"{watts:g} W per metre is less than strips like this take, at least {least:.2g}. It does not count."))
            elif watts > most:
                self.odd.append(("watts", f"{watts:g} W per metre is more than strips like this take, up to {most:.3g}. Is that for the whole roll?"))
        if self.white is None and volts in (12, 24) and entry.get("chipset") == "WS2815":  # its three colors are in a row: red alone takes as much as white
            self.white = self.dark + COLOR * count
        counted = self.dark + 3 * count * self.color
        self.full = counted if self.white is None else max(self.white, counted) if self.each else self.white
        self.may, doubted = 1000 * SHARE * (amps or usual_), amps and self.full > DOUBTED and 1000 * amps > MUCH * self.full and self.said.get("sure") != amps
        if doubted:
            self.may = min(self.may, DOUBTED)
            self.odd.insert(0, ("amps", f"{amps:g} A is much for this strip, which takes up to {self.full / 1000:.1f} A. Is that on the label of its supply? Until you say so, it counts as {DOUBTED / 1000:g} A."))
        self.plugged = self.said.get("plug") is not False and self.may > PLUG
        self.may = min(self.may, PLUG) if self.plugged else self.may
        self.unsure, self.usual = guesses(entry), usual_
        self.asks = ("tell which power supply it has" if amps is None and "amps" not in self.unsure or watts and not volts else
                     "look at its power supply again" if self.odd else
                     "tell whether its current goes through the small plug" if self.plugged and "plug" not in self.said else
                     "tell how long it is" if watts and not long else
                     "tell how many LEDs each metre has" if guessed and not self.unsure else "")
        self.step, self.at = 255, None  # how bright it was last, of 255, and when that was less than it should be

    def tells(self):
        """What full white comes to, in words, or "" as long as the volts or the amperes are missing and nobody said not to know them."""
        amps = self.said.get("amps")
        if not amps and "amps" not in self.unsure or "volts" not in self.said and "volts" not in self.unsure:
            return ""
        share, text = self.fits(b"\xff" * 3) / 255, f"Full white takes up to {self.full / 1000:.1f} A"
        if share == 1:
            return f"{text}, less than what you entered for its supply, so white is not dimmed."
        why = (f"{DOUBTED / 1000:g} A count until you have looked at the amperes again" if self.odd and self.odd[0][0] == "amps" else
               f"{self.usual:g} A are taken for its supply until you say how many it gives" if not amps else
               f"the small plug carries {PLUG / 1000:g} A" if self.plugged else f"you entered {amps:g} A for its supply, of which {self.may / 1000:.3g} A may be used for hours")
        guess = f" {self.guessed[0].upper()}{self.guessed[1:]}, so it may be darker than it has to be." if self.guessed else ""
        return f"{text}, {why}, so white is dimmed to {share * 100:.0f} %. Other colors are rarely dimmed.{guess}"

    def draws(self, frame, step=255):
        """mA. With the watts of the seller each light counts by its brightest color, as nobody says what one color alone takes of them. Each LED of a 5 V
        strip takes its 20 mA for each color, whatever a seller says, so there the way that finds more counts."""
        sent = frame.translate(_DIM[step]).translate(self.curve)
        counted = self.dark + sum(sent) / len(sent) * 3 * self.count * self.color / 255
        if self.white is None:
            return counted
        told = self.dark + (self.white - self.dark) * sum(map(max, sent[::3], sent[1::3], sent[2::3])) * 3 / len(sent) / 255
        return max(told, counted) if self.each else told

    def fits(self, frame, top=255):
        """The greatest step up to `top` with which it draws no more than it may, or 0."""
        if self.draws(frame, top) <= self.may:
            return top
        low, high = 0, top
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (middle, high) if self.draws(frame, middle) <= self.may else (low, middle)
        return low

    def dim(self, frame, rise=RISE):
        """The frame as it may go out. Down at once, up slowly."""
        self.step = self.fits(frame, min(255, self.step + rise))
        if self.step == 255:
            return frame
        self.at = time.monotonic()
        return frame.translate(_DIM[self.step])

    def most(self):
        """The most brightness, of 255, for an effect that a controller runs by itself: as if it were white everywhere."""
        most = 255 if self.full <= self.may else max(0, int((self.may - self.dark) / (self.full - self.dark) * 255))
        self.at = self.at if most == 255 else time.monotonic()
        return most

    def says(self):
        """What to tell the user, or "". What they have not answered stays until they do."""
        if self.at is None or not self.asks and time.monotonic() > self.at + HOLD:
            return ""
        return (f"Dimmed: {self.asks}" if self.asks else "Dark: its lights take more than its supply can give" if self.dark >= self.may else
                "Dimmed, as not all of its numbers are known" if self.unsure else
                "Dimmed to what its small plug can carry" if self.plugged else "Dimmed to what its supply can give")
