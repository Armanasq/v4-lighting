"""How bright a strip may be on the power supply that its user chose. It helps against a supply that is too small, from what they say and an
estimate of what the colors take. It measures nothing, so a fuse or a supply that switches itself off is still needed.

Nobody but the user knows that supply, so the answers are in the entry of the strip, and what is missing counts as little:

    "volts": 12, "amps": 5     from the label of the supply
    "watts": 10                for each metre of the strip, as its seller prints it. It counts only with a length that somebody measured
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
DENSE = 144         # LEDs on a metre of a 5 V strip if nobody says: the most that are usual, so that it is never taken for less than it is
# LED chips as sellers name them: the volts of strips with them, the usual one first; how many LEDs one chip usually lights; and the order in which its
# data sheet wants the colors, where that is sure. This only fills in answers that the user sees and can change, but for the volts, see clash()
CHIPS = {"WS2812B": ((5,), 1, "GRB"), "WS2813": ((5,), 1, "GRB"), "SK6812": ((5,), 1, "GRB"), "APA102": ((5,), 1, "BGR"), "WS2815": ((12,), 1, ""), "WS2811": ((12, 24, 5), 3, "RGB")}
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
    return found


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


class Supply:
    """What feeds one strip. `count`: its lights that take 20 mA for each color, or groups of them in a row. `usual`: its amperes if nobody says.
    `curve`: what the driver makes of a byte before it sends it."""
    def __init__(self, entry, count, usual, curve=PLAIN):
        self.said, self.curve = checked(entry), curve
        volts = self.said.get("volts")
        self.may = 1000 * SHARE * self.said.get("amps", usual)
        self.plugged = self.said.get("plug") is not False and self.may > PLUG
        self.may = min(self.may, PLUG) if self.plugged else self.may
        self.dark = count * (1 if (volts or (12 if "zone" in entry else 5)) == 5 else 2)
        self.count, self.each = count, volts == 5
        long = entry.get("length", 0) / 1000
        self.white = max(self.dark, 1000 * self.said["watts"] * long / volts) if volts and "watts" in self.said and long and count / long <= CROWD else None
        self.asks = ("tell which power supply it has" if "amps" not in self.said or "watts" in self.said and not volts else
                     "tell whether its current goes through the small plug" if self.plugged and "plug" not in self.said else
                     "tell how long it is" if "watts" in self.said and self.white is None else "")
        self.step, self.at = 255, None  # how bright it was last, of 255, and when that was less than it should be

    def draws(self, frame, step=255):
        """mA. With the watts of the seller each light counts by its brightest color, as nobody says what one color alone takes of them. Each LED of a 5 V
        strip takes its 20 mA for each color, whatever a seller says, so there the way that finds more counts."""
        sent = frame.translate(_DIM[step]).translate(self.curve)
        counted = self.dark + sum(sent) / len(sent) * 3 * self.count * COLOR / 255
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
        full = max(self.white or 0, self.dark + 3 * self.count * COLOR) if self.each or not self.white else self.white
        most = 255 if full <= self.may else max(0, int((self.may - self.dark) / (full - self.dark) * 255))
        self.at = self.at if most == 255 else time.monotonic()
        return most

    def says(self):
        """What to tell the user, or "". What they have not answered stays until they do."""
        if self.at is None or not self.asks and time.monotonic() > self.at + HOLD:
            return ""
        return (f"Dimmed: {self.asks}" if self.asks else "Dark: its lights take more than its supply can give" if self.dark >= self.may else
                "Dimmed to what its small plug can carry" if self.plugged else "Dimmed to what its supply can give")
