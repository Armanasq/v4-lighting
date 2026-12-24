"""The features inside the Razer devices themselves: brightness, Game Mode, the macro light, polling
rate and the effects that run without this computer. Thin wrappers around native/v4hid.c.

The window may not use this module. It sends the service plain messages, which request() takes:

    {"id": 7, "set": "brightness", "value": 128, "keep": true}
    {"id": 8, "effect": "wave", "option": 1, "colors": [], "keep": false}
    {"id": 9, "read": true}

and gets one plain answer for each, from request() or a later step():

    {"id": 7, "error": null, "value": 128}
    {"id": 8, "error": "refused", "message": "The device refused this"}
    {"id": 9, "error": null, "values": {"brightness": 128, "polling_rate": null, ...}}

abilities() says what a model has, also as plain data and without opening the device. An effect runs
until the next frame, so stop drawing on a device while its own effect should be seen. With "keep" a
value survives the release of the device, until it is unplugged; otherwise release puts the old one back.
"""
import ctypes
import errno

# In the order of `enum effect_name` and `enum setting_name` in v4hid.c.
EFFECTS = ("none", "static", "spectrum", "breathing_random", "breathing_one", "breathing_two", "wave", "wheel",
           "reactive", "starlight_random", "starlight_one", "starlight_two")
DIRECTIONS = ("wave", "wheel")  # their option is a direction; the option of all others is a speed
VALUES = {"brightness": list(range(256)), "game_mode": [0, 1], "macro_light": [0, 1], "macro_blink": [0, 1],
          "polling_rate": [125, 250, 500, 1000, 2000, 4000, 8000]}
ERRORS = {
    errno.EOPNOTSUPP: ("unsupported", "The device does not have this"),
    errno.EREMOTEIO: ("refused", "The device refused this"),
    errno.ETIMEDOUT: ("silent", "The device did not answer"),
    errno.EPROTO: ("odd", "The device gave an answer that makes no sense"),
    errno.EBADMSG: ("ignored", "The device agreed, but kept its old value"),
    errno.EINVAL: ("invalid", "This value is not possible"),
}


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
    Use it from one thread, the one that draws on the device."""
    def __init__(self, driver, device, product):
        self.driver, self.device, self.abilities = driver, device, abilities(driver, product)
        self.waiting = {}  # {what: newest message}, so a dragged slider sends only where it is now
        for name in VALUES:
            getattr(driver, f"v4_{name}").argtypes = [ctypes.c_void_p]
            getattr(driver, f"v4_set_{name}").argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
        driver.v4_effect.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_int]

    def get(self, name):
        return _checked(getattr(self.driver, f"v4_{name}")(self.device))

    def set(self, name, value, keep=False):
        _checked(getattr(self.driver, f"v4_set_{name}")(self.device, value, keep))
        return value

    def effect(self, name, option=0, colors=(), keep=False):
        first, second = [r << 16 | g << 8 | b for r, g, b in colors] + [0] * (2 - len(colors))
        _checked(self.driver.v4_effect(self.device, EFFECTS.index(name), option, first, second, keep))

    def read(self):
        """{name: value}, with None for what the device can't tell."""
        values = {}
        for name, about in self.abilities["settings"].items():
            try:
                values[name] = self.get(name) if about["readable"] else None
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
            answer = {"id": message.get("id"), "error": None}
            try:
                if what == "read":
                    answer["values"] = self.read()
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
        def whole(value):
            return type(value) is int
        if type(message.get("keep", False)) is not bool:
            raise ValueError
        if message.get("read") is True:
            return "read"
        if "effect" in message:
            about = self.abilities["effects"][message["effect"]]
            option, colors = message.get("option", 0), message.get("colors", ())
            if not whole(option) or not (1 <= option <= about["options"] if about["options"] else option == 0):
                raise ValueError
            if len(colors) != about["colors"] or not all(len(c) == 3 and all(whole(v) and 0 <= v <= 255 for v in c) for c in colors):
                raise ValueError
            return "effect"
        if not whole(message["value"]) or message["value"] not in self.abilities["settings"][message["set"]]["values"]:
            raise ValueError
        return message["set"]
