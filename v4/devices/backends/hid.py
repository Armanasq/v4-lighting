"""Every USB light that has a small driver of its own on native/hid_light.h. Which product has which driver is said in the
product list (devices/products): its family names the file in native/, and here nothing depends on a product. A family with "match"
needs no list: it knows its devices of any maker by what they declare. If several do, the most particular is asked first.

    "lights": {"hid": {"on": ["048d:6006"],                     products that the user wants to try. With the name behind it, "feed:0001 Corne", only
                                                                the one that is called so: makers of small series take any number, and share some
                       "outputs": {"16d5:2a08": [30, 0, 24]}}}   how many lights are on each output of a hub or mainboard

An output that can't say its number itself gets no colors before the user has said it.

A product that nobody has tried on a real device yet ("proof": "written") stays dark until the user asks for it. The
C driver checks the device again by itself, and every byte that it sends.
"""
import ctypes
import errno
import math
import os
import time

from ...core.layout import KEYS, MAIN, USAGES, WIDTH
from ...system import setup
from .. import shapes, wear
from ..base import TESTED, WRITTEN, Light, NotReady
from ..detect import shown
from ..products import dangers, families, fits, matching, products
from . import lamparray

RETRY = 30  # seconds before a device that did not answer is asked again
STILL = 5   # seconds that a color must stand still before a light gets it that may store each one
KEY = 19050  # from one key to the next, in um
_later = {}  # {node: when it may be asked again}


def load(name):
    try:
        driver = ctypes.CDLL(str(setup.build_driver(name)))
    except setup.SetupError as error:
        raise NotReady(str(error), "compiler") from None
    driver.hl_open.restype = ctypes.c_void_p
    driver.hl_open.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int), ctypes.c_int]
    driver.hl_frame.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    driver.hl_place.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int32)]
    for function in (driver.hl_lights, driver.hl_version, driver.hl_release, driver.hl_close):
        function.argtypes = [ctypes.c_void_p]
    return driver


def placed(id, name, lamps):
    """(device, the place in the frame of each light, who says where they are) of a keyboard whose driver knows (x, y, key) of each light. With only
    the key it is where that is on a full keyboard; a light without a key is then below them, one after another."""
    at = {(row, column): (int((x + size / 2 - MAIN) * KEY), int((row + .5) * KEY)) for _, row, column, x, size, *_ in KEYS}
    told, extra = [], 0
    for x, y, key in lamps:
        if x < 0:
            x, y = at.get(USAGES.get(key), (extra * KEY + KEY // 2, 13 * KEY // 2))
            extra += USAGES.get(key) not in at
        told.append((x, y, 0, 0, 0, key, 0))
    width, height = (max(lamp[axis] for lamp in told) + KEY // 2 for axis in (0, 1))
    device, cells = lamparray.shape(id, name, (len(told), width, height, 0, 1, 0), told)
    return device, [3 * (row * device.columns + column) for row, column in cells], "device" if all(x >= 0 for x, *_ in lamps) else "assumed"


class HidLight(Light):
    state = None

    def __init__(self, id, product, node, release, outputs=()):
        family = families()[product["family"]]
        self.driver, error = load(family["native"]), ctypes.c_int()
        self.handle = self.driver.hl_open(str(node).encode(), int(release or "0", 16), ctypes.byref(error), (ctypes.c_int * len(outputs))(*outputs), len(outputs))
        if not self.handle:
            raise OSError(-error.value, os.strerror(-error.value))
        count = self.driver.hl_lights(self.handle)
        rows, columns = product.get("shape") or family.get("shape") or (1, count)
        if rows * columns != count or not count:
            self.close()
            raise OSError(None, f"it has {count} lights and not {rows} x {columns}")
        place, self.places, self.wanted, self.since = (ctypes.c_int32 * 3)(), None, None, 0.
        lamps = [tuple(place) for i in range(count) if not self.driver.hl_place(self.handle, i, place)]
        if lamps:
            self.device, self.places, self.map = placed(id, product["name"], lamps)
        else:
            self.device = shapes.matrix(id, product["name"], product["kind"] if product["kind"] in shapes.BODIES else "other", rows, columns)
        self.proof, self.fps = TESTED if product["proof"] == "tested" else WRITTEN, family["fps"]
        self.one_color = family["keeps"]  # then it gets only what the user has set, and only when that stands still
        self.shown, self.sent, self.log = None, False, f"changes-{id.replace(':', '-')}.json"

    def facts(self):
        version = self.driver.hl_version(self.handle)
        return {"firmware": f"{version >> 8}.{version & 255}"} if version > 0 else {}

    def draw(self, frame):
        if self.places:
            frame = b"".join([frame[i:i + 3] for i in self.places])
        if self.one_color:
            now = time.monotonic()
            if frame != self.wanted:
                self.wanted, self.since = frame, now
            wait = self.since + STILL - now
            self.state = f"Follows in {math.ceil(wait)} s" if wait > 0 else None
            if wait > 0 or frame == self.shown:
                return False
            if len(wear.changes(self.log)) > wear.MOST - 2:  # one is kept for the hand-back
                self.state = "Keeps its light today: its changes are used up"
                return False
            wear.changes(self.log, 1)  # before it is sent: one that fails may have changed it
        self.shown, self.sent = None, True
        error = self.driver.hl_frame(self.handle, frame, len(frame))
        if error:
            raise OSError(-error, os.strerror(-error))
        self.shown = frame

    def release(self):
        try:
            if self.one_color and self.sent:
                wear.changes(self.log, 1)
        finally:
            if self.sent or not self.one_color:  # where nothing was drawn there is nothing to hand back
                self.driver.hl_release(self.handle)
            self.close()

    def close(self):
        self.driver.hl_close(self.handle)
        self.handle = None


def connected():
    """[(id, [product, ...], node, release)] of what is plugged in and has a driver here; of several products the first that opens is it. Two of
    one model get ids of their own."""
    found, seen, itself = [], {}, {}

    def add(number, *more):
        seen[number] = seen.get(number, 0) + 1
        found.append((number + (f"#{seen[number]}" if seen[number] > 1 else ""), *more))
    for number, interface, release, node in setup.interfaces():
        fitting = [product for product in products().get(number, ()) if fits(product, {"release": release})]
        if len(fitting) == 1 and families()[fitting[0]["family"]]["driver"] == "backends.hid" and fitting[0]["interface"] == interface:
            add(number, fitting, node, release)
    for family, match in matching():
        for number, name, node in setup.declared(**match):
            if number not in products() and number not in dangers():  # a number of shared.json is nobody's: a wrong command can break it
                itself.setdefault((number, node), []).append({"id": number, "name": shown(name), "kind": "keyboard", "family": family, "proof": "written"})
    for (number, node), fitting in sorted(itself.items()):
        add(number, fitting, node, "")
    return found


def find(known, options):
    lights, problem, wanted, outputs = [], None, options.get("on") or [], options.get("outputs") or {}
    for id, fitting, node, release in connected():
        product = fitting[0]
        if id in known or time.monotonic() < _later.get(node, 0):
            continue
        if product["proof"] != "tested" and not any(agreed in wanted for agreed in (product["id"], f"{product['id']} {product['name']}")):
            problem = problem or NotReady(f"There is a driver for the {product['name']}, but nobody has tried it on a real one. Switch it on to try it")
        elif not os.access(node, os.R_OK | os.W_OK):
            problem = NotReady("V4 Lighting needs permission to control the lights", f"qmk-access:{product['id']}" if "match" in families()[product["family"]] else "access")
        else:
            for product in fitting:
                try:
                    said = outputs.get(id) or outputs.get(product["id"]) or ()
                    said = said if isinstance(said, list) and all(type(n) is int and 0 <= n < 1 << 16 for n in said) else ()
                    lights.append(HidLight(id, product, node, release, said))
                    _later.pop(node, None)  # another family may have failed before
                    break
                except OSError as error:
                    _later[node] = time.monotonic() + RETRY
                    problem = NotReady({errno.ENODATA: f"Enter how many lights are on each output of the {product['name']}. It does not say so itself",
                                        errno.E2BIG: f"There are too many lights on the outputs of the {product['name']}, more than it can feed or V4 Lighting can show",
                                        errno.EOPNOTSUPP: f"The {product['name']} has a version that its driver doesn't know yet, so nothing was changed on it",
                                        errno.ESHUTDOWN: f"Switch on the light of the {product['name']} with its own keys, or choose another effect there: V4 Lighting "
                                                         "could not give back a light that is off, or an effect that the keyboard has no name for",
                                        errno.EPROTONOSUPPORT: f"The {product['name']} answers, but has no lights that V4 Lighting can control",
                                        }.get(error.errno, f"The {product['name']} did not answer ({error.strerror})"))
                    if error.errno != errno.EPROTONOSUPPORT:  # it said so itself, so the next family may ask
                        break
    if problem and not lights:
        raise problem
    return lights
