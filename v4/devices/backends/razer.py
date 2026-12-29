"""The app's own driver (native/v4hid.c), straight to Razer devices. Needs no other software.

The BlackWidow V4 and Goliathus were tried on real ones. The others come from OpenRazer's source (see
tests/support/make_razer.py), get only colors and what controls.KEPT names, and stay dark until the user asks for them (untried.py). Those that
are "unlit" get no colors: only what KEPT names. Where OpenRazer has such a device, it keeps it: see setup.light_nodes().
The driver checks each device and every byte it sends, with a list of its own.
"""
import contextlib
import ctypes
import errno
import itertools
import os
import time
from dataclasses import replace
from functools import partial

from ...core import secrets
from ...core.scene import BLACKWIDOW_V4, GOLIATHUS
from ...system import setup
from .. import products, shapes, untried, wear
from ..base import AGAIN, TESTED, WRITTEN, Light, NotReady, first
from ..controls import KEPT, ControlError, Controls, near

UNTRIED = {setup.UNTRIED + id[5:]: product for id, found in products.products().items() for product in found if "protocol" in product}

PAUSE = .25, 5.  # seconds until the next frame after an answer that is not "done", twice as many each time, up to the second
SEEN = 4  # seconds that an effect of its own is seen, after it was tried or stored, before the next frame
YEAR = 1000  # changes of its own memory in a year
BATTERY = 10, 300  # seconds until a battery is asked for its charge: after it was opened, and from one time to the next
# REPLY_* in native/v4hid.c. 0 only says that there is no answer yet. "Asleep or busy" also stands for no answer at all.
ANSWERS = {0: None, 2: None, 3: "Refuses the colors", 5: "Does not know these commands"}
_ids = {}  # {node: id}: of two of one model the second keeps its own when the first is unplugged


def _device(product):
    """The shape that backends/openrazer.py gives it, which has the same two numbers."""
    kind = {"laptop": "keyboard"}.get(product["kind"], product["kind"])
    return shapes.matrix(product["id"], product["name"], kind if kind in ("keyboard", "keypad", "mouse", "mousepad", "headset") else "other",
                         product["protocol"]["rows"], product["protocol"]["columns"])


DEVICES = {"keyboard": BLACKWIDOW_V4, "pad": GOLIATHUS, **{name: _device(product) for name, product in UNTRIED.items()}}


def device_rows(frame):
    """The frame as the BlackWidow V4 itself counts it. In its key rows column 0 has no light and every key
    is one column further right than in core/layout.py. The light bars, in row 6, are not shifted.
    Sources that agree: OpenRGB's razer_blackwidow_v4_layout, and razerdash, which lit each light of a real one."""
    row = BLACKWIDOW_V4.columns * 3
    return b"".join(bytes(3) + frame[r * row:(r + 1) * row - 3] for r in range(6)) + frame[6 * row:]


def load():
    try:
        driver = ctypes.CDLL(str(setup.build_driver()))
    except setup.SetupError as error:
        raise NotReady(str(error), "compiler") from None
    driver.v4_open.restype = ctypes.c_void_p
    driver.v4_open.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
    driver.v4_frame.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    driver.v4_serial.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    for function in (driver.v4_release, driver.v4_close, driver.v4_version, driver.v4_status, driver.v4_layout):
        function.argtypes = [ctypes.c_void_p]
    return driver


class RazerColors(Light):
    """A model whose lights get only colors. Only a missing device ends it. What it said to a frame is read each time, as OpenRazer does: that sends
    nothing. One that is busy, asleep or says no gets fewer and fewer frames until it takes one: questions of others got lost in the frames of
    another program (OpenRazer issue 2290). The two models that were tried don't do this.

    `controls` has what the device keeps itself, such as the resolution of a mouse. Nothing of it is read or changed before the window asks, see
    adjust(), but for the battery: seldom, one question after a frame that the device took, so not while it sleeps."""

    def __init__(self, driver, node, device, product, options):
        error = ctypes.c_int()
        self.driver, self.device = driver, device
        self.belongs(products.families()["razer"])
        self.proof = TESTED if product["proof"] == "tested" else WRITTEN
        self.fps = min(self.fps, 1e6 / (product["protocol"]["pause"] * (device.rows + 1)))
        self.handle = driver.v4_open(str(node).encode(), ctypes.byref(error))
        if not self.handle:
            raise NotReady(f"{device.name} did not answer ({os.strerror(-error.value)})")
        version = driver.v4_version(self.handle)
        self.controls = Controls(driver, self.handle, int(device.id[5:9], 16), self._spend)
        self._facts = {"firmware": f"{version >> 8}.{version & 255}" if version > 0 else "", "serial": "", **self._own({})}
        self.asks, self.charge = [], time.monotonic() + BATTERY[0]
        self.state, self.battery, self.shown, self.sent, self.pause = None, product.get("battery", False), None, 0., 0.
        self.refused = partial(untried.refusal, product, options)

    def facts(self):
        return self._facts

    def _own(self, settings):
        """For the window: the values that are known, what each can be, and the last answer to a change."""
        self.alone, saved = 0., secrets.read(self._file("light"))  # until when it runs an effect of its own, tried by the user
        return {"settings": settings, "can": self.controls.can, "told": None, "effects": self.controls.abilities["effects"], "near": None,
                "light": saved if saved and self.controls.rest(saved) else None}

    def _file(self, name):
        return f"{name}-{self.device.id.replace(':', '-')}.json"

    def _spend(self):
        """Count one change of the device's own memory before it is sent, or refuse it."""
        file, year = self._file("settings"), self._file("settings-year")
        try:
            if len(wear.changes(file)) >= wear.MOST:
                raise ControlError("used up", f"Its settings were changed {wear.MOST} times today. That is the limit, as its memory wears. Go on tomorrow")
            if len(wear.changes(year, period=365 * wear.DAY)) >= YEAR:
                raise ControlError("used up", f"Its settings were changed {YEAR} times in a year. That is the limit, as its memory wears")
            wear.changes(file, 1)
            wear.changes(year, 1, period=365 * wear.DAY)
        except OSError as error:
            raise ControlError("uncounted", f"Not changed, as the change could not be counted ({error.strerror or error})") from None

    def adjust(self, message, may):
        """What the window asks for, on this light's own thread, see Hub.ask(). `may`: the user was told what a change means and wants it."""
        if message.get("read") is True:
            self._answer(self.controls.request({"read": True}))
        elif "effect" in message and (may or message.get("store") is not True):  # one that is only tried is stored nowhere
            wanted = {key: message.get(key) for key in ("effect", "option", "colors")}
            self._answer(self.controls.request({"id": wanted, **wanted, "store": message.get("store") is True}))
        elif may and message.get("set") in KEPT:
            self._answer(self.controls.request({"id": message["set"], "set": message["set"], "value": message.get("value"), "keep": True}))

    def _answer(self, answers):
        for answer in answers:
            if "values" in answer:
                self._facts["settings"] = answer["values"]
                continue
            if answer["error"] != "replaced":  # the newer one gets an answer too
                name, before = answer["id"], self._facts["told"]
                if isinstance(name, dict):
                    name = self._runs(name, answer)
                else:
                    self._know(*("dpi", "dpi_stages") if name.startswith("dpi") else (name,))  # the resolution may be that of a stage
                self._facts["told"] = {"set": name, "error": answer["error"], "message": answer.get("message", ""), "count": before["count"] + 1 if before else 1}

    def _runs(self, wanted, answer):
        """The device took an effect of its own, or not. What it stores is written down here, as it can't tell. Returns "light" if it stores it, else "try"."""
        if not answer["error"]:
            self.alone = time.monotonic() + SEEN
        if not answer.get("stored"):
            return "try"
        if not answer["error"]:
            self._facts["light"] = {**wanted, "at": time.time()}
            with contextlib.suppress(OSError):  # then only the window and the end of the app don't know it
                secrets.write(self._file("light"), self._facts["light"])
        return "light"

    def _suggest(self):
        """For the window: the effect of its own that comes near what it shows now."""
        if self.look and self._facts["effects"] and self.look is not self.known:
            self.known, self._facts["near"] = self.look, near(self.look, self._facts["effects"])

    heard = 0.
    known = None  # the look that the last suggestion was for

    def _know(self, *names):
        """Read these again."""
        for name in names:
            if name in self.controls.can:
                try:
                    value = self.controls.get(name)
                except ControlError:
                    value = None
                self._facts["settings"] = {**self._facts["settings"], name: value}  # another one, as the service writes the old one down on its own thread

    def draw(self, frame):
        now = time.monotonic()
        if self.controls.waiting:
            self._answer(self.controls.step())
        if now < self.sent + self.pause:
            return False
        if self.battery and frame == self.shown and (now < self.sent + AGAIN or not any(frame)):
            return False
        self._frame(frame)
        self.sent = time.monotonic()
        self.state = ANSWERS.get(self.driver.v4_status(self.handle), "Asleep or busy")
        self.pause = min(max(2 * self.pause, PAUSE[0]), PAUSE[1]) if self.state else 0.
        self.shown = None if self.state else frame
        if not self.state:
            self._ask_battery(now)

    def _ask_battery(self, now):
        """One question at most, and one after the other."""
        if now >= self.charge:
            self.asks, self.charge = ["battery", "charging"], now + BATTERY[1]
        if self.asks:
            self._know(self.asks.pop(0))

    def _frame(self, frame):
        error = self.driver.v4_frame(self.handle, frame, len(frame))
        if error:
            raise OSError(-error, os.strerror(-error))

    def release(self):
        self.driver.v4_release(self.handle)
        self.driver.v4_close(self.handle)
        self.handle = None


class RazerSettings(RazerColors):
    """A model that gets no colors: it has no lights, or this app has no messages for them. Only what it keeps itself, such as the resolution,
    and its battery. So nothing goes to it until the window asks, but the question for the battery."""
    unlit = True

    def __init__(self, driver, node, device, product, options):
        super().__init__(driver, node, device, product, options)
        self.fps = 4  # nothing moves: often enough that what the window asks is done at once
        self.node, self.inode = node, os.stat(node).st_ino

    def draw(self, frame):
        if os.stat(self.node).st_ino != self.inode:  # pulled out: no frame would say so
            raise OSError(errno.ENODEV, os.strerror(errno.ENODEV))
        if self.controls.waiting:
            self._answer(self.controls.step())
        self._ask_battery(time.monotonic())


class RazerLight(RazerColors):
    """One of the two that were tried. Its `controls` have more: brightness, Game Mode and so on."""
    map = "published"
    proof = TESTED  # both of its models, see docs/HARDWARE.md

    def __init__(self, driver, node, device):
        error = ctypes.c_int()
        self.driver, self.device = driver, device
        self.belongs(products.families()["razer"])
        self.handle = driver.v4_open(str(node).encode(), ctypes.byref(error))
        if not self.handle:
            raise NotReady(f"The device did not answer ({os.strerror(-error.value)})")
        self.controls = Controls(driver, self.handle, int(device.id[5:9], 16), self._spend)
        try:
            self._facts = self._ask()
        except OSError as error:
            driver.v4_close(self.handle)
            raise NotReady(f"The device did not answer ({error.strerror})") from None

    def _ask(self):
        version, serial = self.driver.v4_version(self.handle), ctypes.create_string_buffer(23)
        known = self.driver.v4_serial(self.handle, serial) == 0
        return {"firmware": f"{version >> 8}.{version & 255}" if version > 0 else "",
                "serial": serial.value.decode("ascii", "replace") if known else "",
                "layout": self.driver.v4_layout(self.handle),  # negative: it doesn't tell
                **self._own(self.controls.read()), "read": time.strftime("%H:%M")}

    def draw(self, frame):
        if self.controls.waiting:
            self._answer(self.controls.step())
        self._suggest()
        now = time.monotonic()
        if now < self.alone:
            return False
        self._frame(device_rows(frame) if self.device.id.startswith(BLACKWIDOW_V4.id) else frame)
        if now >= self.heard + 1:  # what it said to the last report. That sends nothing
            self.heard, self.state = now, ANSWERS.get(self.driver.v4_status(self.handle), "Asleep or busy")


def find(known, options):
    plugged = {node: name for name, node in setup.all_light_nodes() if name in DEVICES}  # not the light bar of a laptop
    for gone in _ids.keys() - plugged.keys():
        del _ids[gone]
    for node, name in plugged.items():
        if node not in _ids:
            id = DEVICES[name].id
            _ids[node] = next(one for one in itertools.chain([id], (f"{id}#{n}" for n in itertools.count(2))) if one not in _ids.values())
    nodes = {node: name for name in DEVICES for node, its in plugged.items() if its == name and _ids[node] not in known}
    lights, why = [], options.get("why", {})
    for node, name in nodes.items():
        refused = untried.refusal(UNTRIED[name], options) if name in UNTRIED else None
        if refused or not os.access(node, os.R_OK | os.W_OK):
            why[_ids[node]] = refused or NotReady("V4 Lighting needs permission to control the lights", "access")
            continue
        device = DEVICES[name] if _ids[node] == DEVICES[name].id else replace(DEVICES[name], id=_ids[node])
        try:
            driver = load()
            if name in UNTRIED:
                made = RazerSettings if UNTRIED[name].get("unlit") else RazerColors
                lights.append(made(driver, node, device, UNTRIED[name], options))
            else:
                lights.append(RazerLight(driver, node, device))
        except NotReady as error:
            why[_ids[node]] = error  # the other devices still work without it
    if why and not lights:
        raise first(why)
    return lights
