"""The features inside the Razer devices themselves: brightness, Game Mode, the macro light, polling
rate, the effects that run without this computer, and what mice and keyboards have besides lights, such
as their resolution (GEAR). Thin wrappers around native/v4hid.c.

The window may not use this module. It sends the service plain messages, which request() takes:

    {"id": 7, "set": "brightness", "value": 128, "keep": true}
    {"id": 8, "effect": "wave", "option": 1, "colors": [], "keep": false}
    {"id": 9, "read": true}
    {"id": 10, "set": "dpi", "value": [800, 800]}
    {"id": 11, "effect": "static", "colors": [[255, 0, 0]], "store": true}

and gets one plain answer for each, from request() or a later step():

    {"id": 7, "error": null, "value": 128}
    {"id": 8, "error": "refused", "message": "The device refused this"}
    {"id": 9, "error": null, "values": {"brightness": 128, "polling_rate": null, ...}}

abilities() says what a model has, also as plain data and without opening the device. An effect runs
until the next frame, so stop drawing on a device while its own effect should be seen. With "keep" a
value survives the release of the device, until it is unplugged; otherwise release puts the old one back.

What KEPT names may stay in the device's own memory for good, and that wears a little with each change. So
it is sent only if it is another value, `spend` is called before, and nothing puts it back by itself.
An effect with "store" stays there too: the device then shows it whenever no program lights it. It can't tell which one it has,
so the same one is sent again only after the device was opened anew.
"""
import ctypes
import errno
import time

# In the order of `enum effect_name` and `enum setting_name` in v4hid.c.
EFFECTS = ("none", "static", "spectrum", "breathing_random", "breathing_one", "breathing_two", "wave", "wheel",
           "reactive", "starlight_random", "starlight_one", "starlight_two")
DIRECTIONS = ("wave", "wheel")  # their option is a direction; the option of all others is a speed
VALUES = {"brightness": list(range(256)), "game_mode": [0, 1], "macro_light": [0, 1], "macro_blink": [0, 1],
          "polling_rate": [125, 250, 500, 1000, 2000, 4000, 8000]}
# In the order of `enum gear_name`. "dpi": [across, along], "dpi_stages": [the active one, from 1, across, along, across, ...], "sleep": seconds,
# "low_battery" and "battery": percent, "wheel_free", "wheel_faster", "wheel_smart" and "charging": 0 or 1.
GEAR = ("dpi", "dpi_stages", "polling_rate", "sleep", "low_battery", "wheel_free", "wheel_faster", "wheel_smart", "battery", "charging")
KEPT = GEAR[:8]
KEPT_PAUSE = 1.1  # seconds, a little more than POLLING_GAP_NS
ERRORS = {
    errno.EOPNOTSUPP: ("unsupported", "The device does not have this"),
    errno.EREMOTEIO: ("refused", "The device refused this"),
    errno.ETIMEDOUT: ("silent", "The device did not answer"),
    errno.EPROTO: ("odd", "The device gave an answer that makes no sense"),
    errno.EBADMSG: ("ignored", "The device agreed, but kept its old value"),
    errno.EINVAL: ("invalid", "This value is not possible"),
}


RAINBOWS = {"sync": "spectrum", "drift": "spectrum", "cycle": "spectrum", "wave": "wave", "radial": "wheel", "spiral": "wheel"}
NEAR = {"breathe": "breathing_one", "heartbeat": "breathing_one", "stars": "starlight_one"}


def near(look, effects):
    """The effect of the device itself that comes nearest to a look, see Player.meant, as a message has it. `effects`: from abilities()."""
    colors = [[c >> shift & 255 for shift in (16, 8, 0)] for c in look["colors"]] or [[255, 255, 255]]
    colorful = min(max(one) - min(one) for one in zip(*colors)) > 128
    name = (RAINBOWS if colorful else NEAR).get(look["pattern"], "static")
    name = name if name in effects else "spectrum" if colorful else "static"
    return {"effect": name, "option": min(1, effects[name]["options"]), "colors": colors[:effects[name]["colors"]]}


class ControlError(Exception):
    """`kind` is the first word in ERRORS. Losing the device is an OSError instead."""
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


class TooSoon(Exception):
    """Nothing was sent. The driver spaces out changes; ask again with the newest value."""


class _Abilities(ctypes.Structure):
    _fields_ = [("rows", ctypes.c_uint8), ("columns", ctypes.c_uint8), ("settings", ctypes.c_uint8),
                ("readable", ctypes.c_uint8), ("effects", ctypes.c_uint8 * len(EFFECTS)),
                ("options", ctypes.c_uint8 * len(EFFECTS)), ("colors", ctypes.c_uint8 * len(EFFECTS))]


def _checked(result):
    if result >= 0:
        return result
    if result == -errno.EAGAIN:
        raise TooSoon
    if -result in ERRORS:
        raise ControlError(*ERRORS[-result])
    raise OSError(-result, errno.errorcode.get(-result, "unknown error"))


def gear(driver, product):
    """{name: what it can be} of what GEAR names and a model has: [least, most], or for the polling rate each that it takes. [] if it can only be read."""
    found = {}
    for i, name in enumerate(GEAR):
        most = driver.v4_has_gear(product, i)
        least = 106 if most >> 16 else 100  # one byte for each direction can't say 100 to 105: they would set 79
        if most and name == "dpi":
            found[name] = [least, most & 0xFFFF]
        elif most and name == "polling_rate":
            top = 8000 if most & 0x100 else 1000
            found[name] = sorted(top >> i for i in range(8) if most & 0xFF & 1 << i)
        elif most:
            found[name] = {"dpi_stages": [100, most], "sleep": [60, 900], "low_battery": [5, 25], "battery": [], "charging": []}.get(name, [0, 1])
    return found


def _whole(value):
    return type(value) is int


def possible(name, value, can):
    """Whether a value of what KEPT names makes sense. `can`: from gear(). It comes from another process, so nothing is taken for granted."""
    if name not in ("dpi", "dpi_stages"):
        return bool(can) and _whole(value) and (value in can if name == "polling_rate" else can[0] <= value <= can[1])
    if not isinstance(value, list) or not all(map(_whole, value)):
        return False
    first = name == "dpi_stages"
    return all(can[0] <= dpi <= can[1] for dpi in value[first:]) and (len(value) in range(3, 12, 2) and 1 <= value[0] <= len(value) // 2 if first else len(value) == 2)


def abilities(driver, product):
    """{"settings": {name: {"values", "readable"}}, "effects": {name: {"options", "option", "colors"}}}"""
    found = _Abilities()
    driver.v4_abilities.argtypes = [ctypes.c_int, ctypes.POINTER(_Abilities)]
    if driver.v4_abilities(product, ctypes.byref(found)):
        return {"settings": {}, "effects": {}}
    return {
        "settings": {name: {"values": values, "readable": bool(found.readable >> i & 1)}
                     for i, (name, values) in enumerate(VALUES.items()) if found.settings >> i & 1},
        "effects": {name: {"options": found.options[i], "colors": found.colors[i],
                           "option": None if not found.options[i] else "direction" if name in DIRECTIONS else "speed"}
                    for i, name in enumerate(EFFECTS) if found.effects[i]},
    }


class Controls:
    """The features of one open device. `driver` is the loaded library, `device` the handle from v4_open.
    Use it from one thread, the one that draws on the device. `spend` is called before each change of what KEPT names
    and counts it, or raises a ControlError. Without it nothing is counted, as for the checks on real devices."""
    def __init__(self, driver, device, product, spend=None):
        self.driver, self.device, self.product, self.abilities, self.spend = driver, device, product, abilities(driver, product), spend
        self.gear = gear(driver, product)  # of the models that have it; the polling rate of the BlackWidow V4 is one of the settings above
        driver.v4_gear.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
        driver.v4_set_gear.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.c_int]
        self.waiting = {}  # {what: newest message}, so a dragged slider sends only where it is now
        self.stored = None  # the effect that was stored since the device was opened
        self.next = 0.     # when what KEPT names or an effect may be stored again. The driver has the same pause, but it would say so after the change was counted
        for name in VALUES:
            getattr(driver, f"v4_{name}").argtypes = [ctypes.c_void_p]
            getattr(driver, f"v4_set_{name}").argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
        driver.v4_effect.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_int]
        driver.v4_store_effect.argtypes = driver.v4_rest.argtypes = driver.v4_effect.argtypes[:5]

    @property
    def can(self):
        """{name: what it can be} of all that KEPT names, and [] for what can only be read. For the window."""
        rate = self.abilities["settings"].get("polling_rate")
        return {**({"polling_rate": rate["values"]} if rate else {}), **self.gear}

    def get(self, name):
        if name in self.gear:
            values = (ctypes.c_int * 11)()
            count = _checked(self.driver.v4_gear(self.device, GEAR.index(name), values))
            return values[:count] if name in ("dpi", "dpi_stages") else values[0]
        return _checked(getattr(self.driver, f"v4_{name}")(self.device))

    def set(self, name, value, keep=False):
        if name in KEPT and self.spend:
            if time.monotonic() < self.next:
                raise TooSoon
            now = self.get(name)  # and a model may hold another number than the one asked for, which it then has already
            if value == now or name == "dpi" and [self.driver.v4_held(self.product, v) for v in value] == now:
                return value
            self.spend()
            self.next = time.monotonic() + KEPT_PAUSE
        if name in self.gear:
            values = value if isinstance(value, list) else [value]
            _checked(self.driver.v4_set_gear(self.device, GEAR.index(name), (ctypes.c_int * len(values))(*values), len(values)))
            return value
        _checked(getattr(self.driver, f"v4_set_{name}")(self.device, value, keep))
        return value

    @staticmethod
    def _described(name, option=0, colors=()):
        return EFFECTS.index(name), option, *[r << 16 | g << 8 | b for r, g, b in colors], *[0] * (2 - len(colors))

    def effect(self, name, option=0, colors=(), keep=False):
        _checked(self.driver.v4_effect(self.device, *self._described(name, option, colors), keep))

    def store(self, name, option=0, colors=()):
        """Let the device show this from now on whenever no program lights it. It is counted before it is sent, and never sent twice."""
        wanted = self._described(name, option, colors)
        if wanted == self.stored:
            return
        if time.monotonic() < self.next:
            raise TooSoon
        if self.spend:
            self.spend()
        self.next, self.stored = time.monotonic() + KEPT_PAUSE, None
        _checked(self.driver.v4_store_effect(self.device, *wanted))
        self.stored = wanted

    def rest(self, message):
        """Give the device this effect back at the end, as it was stored at another time. Whether that makes sense. Sends nothing."""
        try:
            self._understand({**message, "store": True})
            return self.driver.v4_rest(self.device, *self._described(message["effect"], message.get("option", 0), message.get("colors", ()))) == 0
        except (TypeError, ValueError, KeyError, AttributeError):
            return False

    def read(self):
        """{name: value}, with None for what the device can't tell."""
        values = {}
        for name, readable in {**{name: about["readable"] for name, about in self.abilities["settings"].items()}, **dict.fromkeys(self.gear, True)}.items():
            try:
                values[name] = self.get(name) if readable else None
            except ControlError:
                values[name] = None
        return values

    def request(self, message):
        """Take one message from the window. Returns the answers that are ready, as step() does."""
        try:
            what = self._understand(message)
        except (TypeError, ValueError, KeyError, AttributeError):
            return [{"id": message.get("id") if isinstance(message, dict) else None, "error": "invalid",
                     "message": ERRORS[errno.EINVAL][1]}]
        answers = []
        if what in self.waiting:
            answers.append({"id": self.waiting[what].get("id"), "error": "replaced", "message": "A newer value took its place"})
        self.waiting[what] = message
        return answers + self.step()

    def step(self):
        """Do what is waiting and may be sent now. Call it with every frame. Raises OSError if the device is gone."""
        answers = []
        for what, message in list(self.waiting.items()):
            answer = {"id": message.get("id"), "error": None, **({"stored": True} if what == "store" else {})}
            try:
                if what == "read":
                    answer["values"] = self.read()
                elif what == "store":
                    self.store(message["effect"], message.get("option", 0), message.get("colors", ()))
                elif what == "effect":
                    self.effect(message["effect"], message.get("option", 0), message.get("colors", ()), message.get("keep", False))
                else:
                    answer["value"] = self.set(what, message["value"], message.get("keep", False))
            except TooSoon:
                continue
            except ControlError as error:
                answer.update(error=error.kind, message=str(error))
            except OSError:
                self.waiting.clear()  # never repeat a change that made the device leave
                raise
            del self.waiting[what]
            answers.append(answer)
        return answers

    def _understand(self, message):
        """What a message is about, or ValueError. It comes from another process, so nothing is taken for granted."""
        if type(message.get("keep", False)) is not bool or type(message.get("store", False)) is not bool:
            raise ValueError
        if message.get("read") is True:
            return "read"
        if "effect" in message:
            about = self.abilities["effects"][message["effect"]]
            option, colors = message.get("option", 0), message.get("colors", ())
            if not _whole(option) or not (1 <= option <= about["options"] if about["options"] else option == 0):
                raise ValueError
            if len(colors) != about["colors"] or not all(len(c) == 3 and all(_whole(v) and 0 <= v <= 255 for v in c) for c in colors):
                raise ValueError
            return "store" if message.get("store") else "effect"
        if message["set"] in self.gear:
            if message["set"] not in KEPT or not possible(message["set"], message["value"], self.gear[message["set"]]):
                raise ValueError
            return message["set"]
        if not _whole(message["value"]) or message["value"] not in self.abilities["settings"][message["set"]]["values"]:
            raise ValueError
        return message["set"]
