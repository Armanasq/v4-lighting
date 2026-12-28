"""Every USB light that has a small driver of its own on native/hid_light.h. Which product has which driver is said in the
product list (devices/products): its family names the file in native/, and here nothing depends on a product. A family with "match"
needs no list: it knows its devices of any maker by what they declare. If several do, the most particular is asked first.

    "lights": {"hid": {"outputs": {"16d5:2a08": [30, 0, 24]}}}     how many lights are on each output of a hub or mainboard

An output that can't say its number itself gets no colors before the user has said it.

A product that nobody has tried on a real device yet stays dark until the user asks for it, see untried.py. The
C driver checks the device again by itself, and every byte that it sends.

A family with "helper" takes its colors on a part that also reports keys, or on one without a device file. Its driver is in native/key_light.c, which
runs as root and gets nothing but the pictures, see Helper.

The same drivers run on Windows, see system/windows_hid.py. Nobody has tried them there, so there every product waits for its user.
"""
import ctypes
import errno
import os
import select
import struct
import subprocess
import sys
import time
from functools import partial

from ...core.layout import KEYS, MAIN, USAGES
from ...system import setup, windows_hid
from .. import catalog, shapes, untried
from ..base import AGAIN, TESTED, WRITTEN, Light, NotReady, first, keep_ids
from ..detect import shown
from ..products import dangers, families, fits, matching, products
from . import lamparray

RETRY = 30  # seconds before a device that did not answer is asked again
KEY = 19050  # from one key to the next, in um
_later = {}  # {(node, what the user said about its outputs): (when it may be asked again, what the user is told until then)}
_ids = {}  # {(USB number, node): its id}, see keep_ids()


def load(name):
    try:
        driver = windows_hid.load(name) if setup.WINDOWS else ctypes.CDLL(str(setup.build_driver(name)))
    except (setup.SetupError, OSError) as error:
        raise NotReady(str(error), "compiler") from None
    driver.hl_open.restype = ctypes.c_void_p
    driver.hl_open.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int), ctypes.c_int]
    driver.hl_frame.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    driver.hl_place.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int32)]
    for function in (driver.hl_lights, driver.hl_version, driver.hl_release, driver.hl_close):
        function.argtypes = [ctypes.c_void_p]
    return driver


class Helper:
    """The calls of a driver as load() gives them, made by native/key_light.c in a process of its own. What both say to each other stands there.
    The handle is the process."""
    COMMAND = "pkexec", "--disable-internal-agent"
    OPENS, DRAWS, ENDS = 15, 3, 2  # seconds that it may take. It limits its own waiting, so more means that it hangs

    def hl_open(self, node, release, error, outputs, count):
        """`release` is not told: the program reads it itself."""
        self.process = subprocess.Popen([*self.COMMAND, str(setup.KEY_LIGHT), node.decode()], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        code, self.lights, self.version = self._hear(3, self.OPENS)
        if not code:
            return self.process
        self.hl_close(self.process)
        error._obj.value = -errno.EACCES if self.process.returncode in (126, 127) else code  # of pkexec: it may not, or could not, start it

    def _hear(self, count, seconds):
        """So many numbers, or an error and zeros."""
        said, until = b"", time.monotonic() + seconds
        while len(said) < 4 * count:
            if not select.select([self.process.stdout], [], [], max(0, until - time.monotonic()))[0]:
                return -errno.ETIMEDOUT, *[0] * (count - 1)
            more = self.process.stdout.read(4 * count - len(said))
            if not more:
                return -errno.EIO, *[0] * (count - 1)
            said += more
        return struct.unpack(f"={count}i", said)

    def hl_lights(self, process):
        return self.lights

    def hl_version(self, process):
        return self.version

    def hl_place(self, process, light, place):
        return -errno.EOPNOTSUPP

    def hl_frame(self, process, frame, length):
        try:
            process.stdin.write(frame)
        except OSError as problem:
            return -problem.errno
        return self._hear(1, self.DRAWS)[0]

    def hl_release(self, process):
        """The end of the line, in hl_close(), is what gives the light back."""

    def hl_close(self, process):
        process.stdin.close()
        try:
            process.wait(self.ENDS)
        except subprocess.TimeoutExpired:  # nobody but root may end it. It does itself once the device answers
            pass
        process.stdout.close()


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


def outputs(options, id):
    """How many lights are on each output, as the user said for this device or for all of its model."""
    known = options.get("outputs")
    said = known.get(id) or known.get(id[:9]) if isinstance(known, dict) else None
    return tuple(said) if isinstance(said, list) and all(type(n) is int and 0 <= n < 1 << 16 for n in said) else ()


def _failure(code):
    """The OSError for what a driver says. Windows has no words for this one."""
    return OSError(code, "timed out" if setup.WINDOWS and code == errno.ETIMEDOUT else os.strerror(code))


class HidLight(Light):
    state = None

    def __init__(self, id, product, node, release, outputs=()):
        family = families()[product["family"]]
        self.driver, error = Helper() if family.get("helper") else load(family["native"]), ctypes.c_int()
        self.handle = self.driver.hl_open(str(node).encode(), int(release or "0", 16), ctypes.byref(error), (ctypes.c_int * len(outputs))(*outputs), len(outputs))
        if not self.handle:
            raise _failure(-error.value)
        count = self.driver.hl_lights(self.handle)
        rows, columns = product.get("shape") or family.get("shape") or (1, count)
        if rows * columns != count or not count:
            self.close()
            raise OSError(None, f"it has {count} lights and not {rows} x {columns}")
        place, self.places = (ctypes.c_int32 * 3)(), None
        lamps = [tuple(place) for i in range(count) if not self.driver.hl_place(self.handle, i, place)]
        if lamps:
            self.device, self.places, self.map = placed(id, product["name"], lamps)
        else:
            self.device = shapes.matrix(id, product["name"], product["kind"] if product["kind"] in shapes.BODIES else "other", rows, columns)
        self.proof, self.fps = TESTED if product["proof"] == "tested" else WRITTEN, family["fps"]
        if "moves" in family and all(path != node for *_, path in setup.declared(family["moves"])):
            family = {**family, "keeps": True}  # its firmware may hang under moving pictures
        self.belongs(family)
        self.battery, self.shown, self.sent = product.get("battery", False), None, 0.
        self.closing = max(self.closing, 4 / self.fps)  # a slow one may be in the middle of a frame
        self.outputs = tuple(outputs)

    def same(self, options):
        return outputs(options, self.device.id) == self.outputs

    def facts(self):
        version = self.driver.hl_version(self.handle)
        return {"firmware": f"{version >> 8}.{version & 255}"} if version > 0 else {}

    def draw(self, frame):
        now, still = time.monotonic(), frame == self.shown
        if self.battery and still and now < self.sent + AGAIN:
            return False  # no source says that it needs that to stay lit
        self.shown, self.sent = frame, now
        if self.places:
            frame = b"".join([frame[i:i + 3] for i in self.places])
        error = self.driver.hl_frame(self.handle, frame, len(frame))
        if error:
            raise _failure(-error)

    def release(self):
        if not self.one_color or self.still.sent:  # where nothing was drawn there is nothing to hand back
            self.driver.hl_release(self.handle)
        self.close()

    def close(self):
        self.driver.hl_close(self.handle)
        self.handle = None


def connected():
    """[(id, [product, ...], node, release)] of what is plugged in and has a driver here; of several products the first that opens is it. Two of
    one model get ids of their own."""
    found, itself, computer = [], {}, catalog.computer()
    helped = [] if setup.WINDOWS else [*setup.interfaces(keys=True), *setup.alone()]
    for number, interface, release, node in [*setup.interfaces(), *helped]:
        fitting = [product for product in products().get(number, ()) if fits(product, {**computer, "release": release})]
        if len(fitting) == 1 and families()[fitting[0]["family"]]["driver"] == "backends.hid" and fitting[0]["interface"] == interface \
                and bool(families()[fitting[0]["family"]].get("helper")) == ((number, interface, release, node) in helped) \
                and sys.platform in families()[fitting[0]["family"]]["systems"] and (setup.WINDOWS or not number.startswith("1532:") or setup.free(node)):
            found.append((number, fitting, node, release))
    for family, match in matching():
        for number, name, node in setup.declared(**match) if sys.platform in families()[family]["systems"] else ():
            if number not in products() and number not in dangers():  # a number of shared.json is nobody's: a wrong command can break it
                itself.setdefault((number, node), []).append({"id": number, "name": shown(name), "kind": "keyboard", "family": family, "proof": "written"})
    for (number, node), fitting in sorted(itself.items()):
        found.append((number, fitting, node, ""))
    if setup.WINDOWS:  # nobody has tried one of these drivers under Windows, whatever the list says
        found = [(number, [{**product, "proof": "written"} for product in fitting], node, release) for number, fitting, node, release in found]
    keep_ids(_ids, {(number, node): number for number, _, node, _ in found})
    return [(_ids[number, node], fitting, node, release) for number, fitting, node, release in found]


def refusal(product, options):
    """As untried.refusal. On Windows the app lights Razer's devices through Synapse, see chroma.py, so these also wait while that runs."""
    why = untried.refusal(product, options)
    if not why and setup.WINDOWS and product["id"].startswith("1532:") and any(one["name"] == "Razer Synapse" for one in untried.running(untried.BESIDE)):
        return NotReady(f"The {product['name']} waits: Razer Synapse is running, and two programs must not light one device. Close Razer Synapse first")
    return why


def find(known, options):
    lights, why = [], options.get("why", {})
    for id, fitting, node, release in connected():
        product = fitting[0]
        said = outputs(options, id)
        until, before = _later.get((node, said), (0, None))
        if id in known:
            continue
        if time.monotonic() < until:
            why[id] = before
            continue
        refused = refusal(product, options)
        if refused:
            why[id] = refused
        elif families()[product["family"]].get("helper") and not setup.KEY_LIGHT.exists():
            why[id] = NotReady("V4 Lighting needs permission to control the lights", "keys")
        elif not setup.WINDOWS and not families()[product["family"]].get("helper") and not os.access(node, os.R_OK | os.W_OK):
            why[id] = NotReady("V4 Lighting needs permission to control the lights", f"qmk-access:{product['id']}" if "match" in families()[product["family"]] else "access")
        else:
            for product in fitting:
                try:
                    lights.append(HidLight(id, product, node, release, said))
                    lights[-1].refused = partial(refusal, product, options)
                    _later.pop((node, said), None), why.pop(id, None)  # another family may have failed before
                    break
                except NotReady as error:  # its driver can't be built. The lights opened before still count
                    why[id] = error
                    break
                except OSError as error:
                    if families()[product["family"]].get("helper") and error.errno == errno.ENODEV and not setup.done("keys"):
                        why[id] = NotReady("V4 Lighting needs permission to control the lights", "keys")  # it is from a version that did not know this one
                        break
                    why[id] = NotReady({errno.ENODATA: f"Enter how many lights are on each output of the {product['name']}. It does not say so itself",
                                        errno.E2BIG: f"There are too many lights on the outputs of the {product['name']}, more than it can feed or V4 Lighting can show",
                                        errno.EBUSY: f"Another copy of V4 Lighting has the {product['name']}",
                                        errno.EOPNOTSUPP: f"The {product['name']} has a version that its driver doesn't know yet, so nothing was changed on it",
                                        errno.ESHUTDOWN: f"Switch on the light of the {product['name']} with its own keys, or choose another effect there: V4 Lighting "
                                                         "could not give back a light that is off, or an effect that the keyboard has no name for",
                                        errno.EPROTONOSUPPORT: f"The {product['name']} answers, but has no lights that V4 Lighting can control",
                                        }.get(error.errno, f"The {product['name']} did not answer ({error.strerror})"))
                    _later[node, said] = time.monotonic() + RETRY, why[id]
                    if error.errno != errno.EPROTONOSUPPORT:  # it said so itself, so the next family may ask
                        break
    if why and not lights:
        raise first(why)
    return lights
