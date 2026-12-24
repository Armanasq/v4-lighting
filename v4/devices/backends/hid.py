"""Every USB light that has a small driver of its own on native/hid_light.h. Which product has which driver is said in the
product list (devices/products): its family names the file in native/, and here nothing depends on a product.

    "lights": {"hid": {"on": ["048d:6006"],                     products that the user wants to try
                       "outputs": {"16d5:2a08": [30, 0, 24]},     how many lights are on each output of a hub
                       "chains": {"0b05:19af": [60, 0, 36]}}}     the same for a driver that always lights the longest chain

Without "chains" a header is one light, so all that hangs on it has one color.

A product that nobody has tried on a real device yet ("proof": "written") stays dark until the user asks for it. The
C driver checks the device again by itself, and every byte that it sends.
"""
import ctypes
import errno
import os
import time

from ...system import setup
from .. import shapes
from ..base import TESTED, WRITTEN, Light, NotReady
from ..products import families, fits, products

RETRY = 30  # seconds before a device that did not answer is asked again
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


class HidLight(Light):
    def __init__(self, id, product, node, release, outputs=(), chains=()):
        family = families()[product["family"]]
        self.driver, error = load(family["native"]), ctypes.c_int()
        self.handle = self.driver.hl_open(str(node).encode(), int(release or "0", 16), ctypes.byref(error), (ctypes.c_int * len(outputs))(*outputs), len(outputs))
        if not self.handle:
            raise OSError(-error.value, os.strerror(-error.value))
        self.lengths, self.chain = (), family.get("chain")
        count = self.driver.hl_lights(self.handle)
        if self.chain:
            headers, self.first = divmod(count, self.chain)  # the lights that it knows itself come first
            chains = [*(chains if isinstance(chains, list) else ()), *[None] * headers][:headers]
            self.lengths = [min(max(n, 0), self.chain) if type(n) is int else None for n in chains]
            count = self.first + sum(1 if n is None else n for n in self.lengths)
        rows, columns = product.get("shape") or family.get("shape") or (1, count)
        if rows * columns != count or not count:
            self.close()
            raise OSError(None, f"it has {count} lights and not {rows} x {columns}")
        self.device = shapes.matrix(id, product["name"], product["kind"] if product["kind"] in shapes.BODIES else "other", rows, columns)
        self.proof, self.fps = TESTED if product["proof"] == "tested" else WRITTEN, family["fps"]
        self.closing = max(self.closing, 4 / self.fps)  # a slow one may be in the middle of a frame

    def facts(self):
        version = self.driver.hl_version(self.handle)
        return {"firmware": f"{version >> 8}.{version & 255}"} if version > 0 else {}

    def draw(self, frame):
        if self.lengths:
            at, parts = self.first * 3, [frame[:self.first * 3]]
            for n in self.lengths:
                own = 3 if n is None else n * 3
                parts.append(frame[at:at + own] * self.chain if n is None else frame[at:at + own].ljust(self.chain * 3, b"\0"))
                at += own
            frame = b"".join(parts)
        error = self.driver.hl_frame(self.handle, frame, len(frame))
        if error:
            raise OSError(-error, os.strerror(-error))

    def release(self):
        self.driver.hl_release(self.handle)
        self.close()

    def close(self):
        self.driver.hl_close(self.handle)
        self.handle = None


def connected():
    """[(id, product, node, release)] of what is plugged in and has a driver here. Two of one model get ids of their own."""
    found, seen = [], {}
    for number, interface, release, node in setup.interfaces():
        fitting = [product for product in products().get(number, ()) if fits(product, {"release": release})]
        if len(fitting) == 1 and families()[fitting[0]["family"]]["driver"] == "backends.hid" and fitting[0]["interface"] == interface:
            seen[number] = seen.get(number, 0) + 1
            found.append((number + (f"#{seen[number]}" if seen[number] > 1 else ""), fitting[0], node, release))
    return found


def find(known, options):
    lights, problem, wanted, outputs = [], None, options.get("on") or [], options.get("outputs") or {}
    for id, product, node, release in connected():
        if id in known or time.monotonic() < _later.get(node, 0):
            continue
        if product["proof"] != "tested" and product["id"] not in wanted:
            problem = problem or NotReady(f"There is a driver for the {product['name']}, but nobody has tried it on a real one. Switch it on to try it")
        elif not os.access(node, os.R_OK | os.W_OK):
            problem = NotReady("V4 Lighting needs permission to control the lights", "access")
        else:
            try:
                said = outputs.get(id) or outputs.get(product["id"]) or ()
                said = said if isinstance(said, list) and all(type(n) is int and 0 <= n < 1 << 16 for n in said) else ()
                lights.append(HidLight(id, product, node, release, said, (options.get("chains") or {}).get(id)))
            except OSError as error:
                _later[node] = time.monotonic() + RETRY
                problem = NotReady({errno.ENODATA: f"Enter how many lights are on each output of the {product['name']}. It does not say so itself",
                                    errno.EOPNOTSUPP: f"The {product['name']} has a version that its driver doesn't know yet, so nothing was changed on it",
                                    }.get(error.errno, f"The {product['name']} did not answer ({error.strerror})"))
    if problem and not lights:
        raise problem
    return lights
