"""Keyboards, mice, strips and cases of any maker that follow the HID LampArray standard, on Windows, through hidapi. It does what
backends/lamparray.py with native/lamparray.c does on Linux, and a device gets the same places in the frame. Only tried against a
simulated device, see tests/lamparray_windows_check.py.

Windows' own Dynamic Lighting can override it. While "Use Dynamic Lighting on my devices" is on (Settings, Personalization, Dynamic
Lighting; also for each device), Windows and the apps that it lets in write to the same lamps, and it does not know about this driver,
which writes to the device itself. Then the two can take turns: the colors flicker or go back to those of Windows, and what this driver
hands back may be taken by Windows at once. For V4 Lighting to have a device, its user switches Dynamic Lighting off for it.

Safety rules, those of native/lamparray.c:
 1. Only a collection that is one LampArray, read from the open device itself, and one that this can follow completely.
 2. Array.allowed() is the only way out. It passes three reports, and every byte that has no meaning must be zero: which lamp do you
    want to tell about, new colors for some lamps, and autonomous mode on or off.
 3. By the standard (26.10, 26.11) none of them is stored: without power the device forgets them.
 4. The device's shortest time between two updates is kept.
While the app draws, the device's own lighting is off, and only this driver switches it on again. So that it was switched off is on the
disk until then: give_back() does it after a crash.

Where Windows differs from Linux:
 - Windows makes a device of its own of each top-level collection and takes only that collection's reports. So a LampArray that shares
   its interface with keys or a mouse is opened too: neither can be read or written through it.
 - The description is not the bytes of the device but what hidapi puts together from what Windows kept of them. It has this collection
   only, and lacks padding at the start or end of a report. At the start, which no LampArray seen has, the fields would be read wrong.
 - A lock of this app's own stands for the lock on the file, and no rule has to give access.

    python -m v4.devices.backends.lamparray_windows    what the connected ones say. It changes no light
"""
import ctypes
import errno
import hashlib
import logging
import time
from collections import namedtuple
from functools import partial

import hid

from ...core import ipc
from ...core.scene import DEVICES
from ...system import setup
from .. import untried
from ..base import Light, NotReady, first, keep_ids
from ..detect import shown
from ..products import families
from .lamparray import RETRY, _note, _taken, shape  # what a device becomes, and the note on the disk, are the same on both systems

REFRESH = 1         # seconds after which it is taken over again and sent everything, in case sleep reset the device
INTERROGATION = 10  # seconds for all lamps together
MAX_LAMPS, MAX_SLOTS, MAX_REPORT, MAX_USAGES, FARTHEST, MAX_INTERVAL, COMPLETE = 1024, 64, 1024, 512, 5_000_000, 2_000_000, 1
LIGHTING = 0x59
ATTRIBUTES, REQUEST, RESPONSE, UPDATE, CONTROL = 0x02, 0x20, 0x22, 0x50, 0x70  # the reports, by the usage of their collection
LAMP_COUNT, WIDTH, HEIGHT, DEPTH, KIND, INTERVAL = range(0x03, 0x09)           # the fields
LAMP_ID, X, Y, Z, PURPOSES, LATENCY = 0x21, 0x23, 0x24, 0x25, 0x26, 0x27
RED_LEVELS, GAIN_LEVELS, PROGRAMMABLE, BINDING, RED, GAIN, FLAGS, AUTONOMOUS, FIELDS = 0x28, 0x2B, 0x2C, 0x2D, 0x51, 0x54, 0x55, 0x71, 0x72
NEEDED = {ATTRIBUTES: (LAMP_COUNT, WIDTH, HEIGHT, INTERVAL), REQUEST: (LAMP_ID,), UPDATE: (LAMP_COUNT, FLAGS),
          RESPONSE: (LAMP_ID, X, Y, RED_LEVELS, RED_LEVELS + 1, RED_LEVELS + 2, PROGRAMMABLE)}

Field = namedtuple("Field", "at size max")  # in bytes, from the report number on; size 0: not there
NONE = Field(0, 0, 0)
Layout = namedtuple("Layout", "reports slots")  # {usage: Report}, and [(field of the lamp, [fields of red, green, blue, intensity])]

_later = {}  # {path: (when it may be asked again, what the user is told until then)}
_open = {}   # {path: USB number} of those in use
_ids = {}    # {(USB number, path): its id}, see keep_ids()


class Report:
    def __init__(self):
        self.id, self.size, self.fields = 0, 0, {}

    def __getitem__(self, usage):
        return self.fields.get(usage, NONE)


def _bad():
    return OSError(errno.EPROTO, "its description of itself can't be followed")


def get(report, field):
    return int.from_bytes(report[field.at:field.at + field.size], "little")


def put(report, field, value):
    report[field.at:field.at + field.size] = (value & (1 << 8 * field.size) - 1).to_bytes(field.size, "little")


def _features(data):
    """Without the inputs and outputs and what was said about them: a LampArray has none of its own, but some have one beside it in
    the same collection. As only_lamps() in native/lamparray.c."""
    kept, said, at = bytearray(), [], 0
    while at < len(data):
        head = data[at]
        item = data[at:at + 1 + (0, 1, 2, 4)[head & 3]]
        at += len(item)
        said.append(item)
        if not head & 0x0C:  # a main item, which uses up what was said
            passed = head & 0xFC in (0x80, 0x90)
            kept += b"".join(one for one in said if not passed or one[0] & 0x0C == 0x04)
            said = []
    return bytes(kept + b"".join(said))


def parse(data):
    """The layout of the reports, as parse() in native/lamparray.c reads it. Strict: every item is understood and every report has
    what it needs, or OSError."""
    if not setup.lamps(data):  # a LampArray, and nothing that could report keys, a pointer or touches
        raise _bad()
    data = _features(data)
    reports = {kind: Report() for kind in (ATTRIBUTES, REQUEST, RESPONSE, UPDATE, CONTROL)}
    slots = [[NONE] * 5 for _ in range(MAX_SLOTS)]  # lamp, red, green, blue, intensity
    usages, bits, seen = [], [0] * 256, {}
    page = size = count = number = kind = depth = applications = at = highest = 0
    while at < len(data):
        head = data[at]
        length = (0, 1, 2, 4)[head & 3]
        item = data[at + 1:at + 1 + length]
        at += 1 + length
        if at > len(data):
            raise _bad()
        value, item_kind = int.from_bytes(item, "little"), head & 0xFC
        if item_kind == 0x04:
            page = value
            continue
        if item_kind == 0x24:
            highest = int.from_bytes(item, "little", signed=True)
            continue
        if item_kind in (0x14, 0x34, 0x44, 0x54, 0x64):  # logical minimum, physical range and unit
            continue
        if item_kind == 0x74:
            size = value
            continue
        if item_kind == 0x84:
            if not 0 < value <= 255:
                raise _bad()
            number = value
            continue
        if item_kind == 0x94:
            count = value
            continue
        if item_kind == 0x08:
            if len(usages) == MAX_USAGES:
                raise _bad()
            usages.append(value if length == 4 else page << 16 | value)
            continue
        if item_kind == 0xA0:
            if not usages:
                raise _bad()
            if value == 1:  # an application: the first thing, and the only one
                if depth or applications or usages[-1] != LIGHTING << 16 | 1:
                    raise _bad()
                applications += 1
            elif not depth:
                raise _bad()
            elif depth == 1:
                kind = usages[-1] & 0xFFFF if usages[-1] >> 16 == LIGHTING else 0
                kind = kind if kind in reports else 0
            depth += 1
        elif item_kind == 0xC0:
            if not depth:
                raise _bad()
            depth -= 1
            if depth == 1:
                kind = 0
        elif item_kind == 0xB0:  # a feature, which is what all reports of a LampArray are
            if not depth or not number or size > 32 or count > 8 * MAX_REPORT or bits[number] + size * count > 8 * (MAX_REPORT - 1):
                raise _bad()
            for i in range(count):
                start, bits[number] = bits[number], bits[number] + size
                usage = usages[min(i, len(usages) - 1)] if usages else 0
                usage, of = usage & 0xFFFF, usage >> 16
                if not kind or of != LIGHTING or usage >= FIELDS:
                    continue
                channel, place = RED <= usage <= GAIN, None
                if kind == UPDATE and (channel or usage == LAMP_ID):
                    slot = seen.get(usage, 0)
                    seen[usage] = slot + 1
                    if slot >= MAX_SLOTS:
                        continue
                    place = slot, usage - RED + 1 if channel else 0
                report = reports[kind]
                old = slots[place[0]][place[1]] if place else report[usage]
                if old.size or not value & 2 or start % 8 or size not in (8, 16, 32) or (report.id and report.id != number):
                    raise _bad()
                new = Field(1 + start // 8, size // 8, highest)
                if place:
                    slots[place[0]][place[1]] = new
                else:
                    report.fields[usage] = new
                report.id = number
        else:  # ranges of usages, push, pop: none belongs in a LampArray
            raise _bad()
        usages = []  # the main items use up what was said about usages
    if depth or applications != 1 or any(not reports[of][usage].size for of, needed in NEEDED.items() for usage in needed):
        raise _bad()
    for report in reports.values():
        report.size = (bits[report.id] + 7) // 8 + 1
    numbers = [report.id for report in reports.values() if report.id]
    if len(numbers) != len(set(numbers)):
        raise _bad()
    # The largest LampCount that an update may have is the number of slots (26.11.1). Many Razer devices have no intensity, and some
    # descriptions name the colors of the first lamps only: then only those places are used.
    most = max(0, min(reports[UPDATE][LAMP_COUNT].max, MAX_SLOTS))
    gain = bool(reports[RESPONSE][GAIN_LEVELS].size)
    used = []
    for lamp, *channels in slots[:most]:
        if not lamp.size or any(bool(field.size) != (c < 3 or gain) for c, field in enumerate(channels)):
            break
        used.append((lamp, channels))
    if not used:
        raise _bad()
    return Layout(reports, used)


class Array:
    """One open LampArray: what native/lamparray.c is on Linux. Every method raises OSError. Used by one thread at a time."""
    def __init__(self, path):
        self.device, self.count, self.taken, self.resend = None, 0, False, False
        self.updated = self.refreshed = 0.
        self.lock = ipc.single_instance(f"Lamps-{hashlib.sha256(path.lower()).hexdigest()[:16]}")
        if not self.lock:
            raise OSError(errno.EBUSY, "another copy of V4 Lighting has it")
        try:
            self.device = hid.device()
            self._hid("open_path", path)
            self.layout = parse(bytes(self._hid("get_report_descriptor")))
            self._interrogate()
        except BaseException:
            self.close()
            raise

    def close(self):
        device, self.device = self.device, None
        lock, self.lock = self.lock, None
        try:
            if device:
                device.close()
        finally:
            if lock and ipc.WINDOWS:
                ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(lock))
            elif lock:  # where its check runs
                lock.close()

    def _hid(self, call, *arguments):
        if not self.device:
            raise OSError(errno.EBADF, "it is closed")
        try:
            return getattr(self.device, call)(*arguments)
        except (OSError, ValueError) as error:
            raise OSError(errno.EIO, str(error)) from None

    def allowed(self, report):
        """Whether this may go to the device. Every report goes through here."""
        request, update, control = (self.layout.reports[kind] for kind in (REQUEST, UPDATE, CONTROL))
        if not 0 < len(report) <= MAX_REPORT or not report[0]:
            return False
        rest = bytearray(report)
        rest[0] = 0

        def take(field):  # takes it out, so that what remains at the end must be zero
            value = get(rest, field)
            put(rest, field, 0)
            return value
        if report[0] == request.id and len(report) == request.size:
            if take(request[LAMP_ID]) >= self.count:
                return False
        elif report[0] == control.id and len(report) == control.size:
            if take(control[AUTONOMOUS]) > 1:
                return False
        elif report[0] == update.id and len(report) == update.size:
            count = take(update[LAMP_COUNT])
            if not 0 < count <= len(self.layout.slots) or take(update[FLAGS]) > COMPLETE:
                return False
            told = set()
            for field, channels in self.layout.slots[:count]:
                lamp = take(field)
                if lamp >= self.count or lamp in told:
                    return False
                told.add(lamp)
                levels = self.levels[lamp]
                if any([take(channel) > level for channel, level in zip(channels, levels)]):
                    return False
        else:
            return False
        return not any(rest)

    def _send(self, report):
        report = bytes(report)
        if not self.allowed(report):
            raise OSError(errno.EPERM, "this driver does not send that")
        if self._hid("send_feature_report", report) != len(report):  # hidapi pads it as Windows wants it, with zeros
            raise OSError(errno.EIO, "it did not take a report")

    def _read(self, kind):
        report = self.layout.reports[kind]
        data = bytes(self._hid("get_feature_report", report.id, MAX_REPORT))
        # Longer than the fields is padding, which the description that Windows gives may not have.
        if len(data) < report.size or data[0] != report.id:
            raise OSError(errno.EPROTO, "its answer can't be read")
        return data[:report.size]

    def _request(self, lamp):
        report = self.layout.reports[REQUEST]
        out = bytearray(report.size)
        out[0] = report.id
        put(out, report[LAMP_ID], lamp)
        self._send(out)

    def _interrogate(self):
        start = time.monotonic()
        attributes, response = self.layout.reports[ATTRIBUTES], self.layout.reports[RESPONSE]
        data = self._read(ATTRIBUTES)
        self.info = tuple(get(data, attributes[usage]) for usage in (LAMP_COUNT, WIDTH, HEIGHT, DEPTH, KIND, INTERVAL))
        count, width, height, depth, _, interval = self.info
        if max(width, height, depth) > FARTHEST or interval > MAX_INTERVAL or not 0 < count <= MAX_LAMPS:
            raise OSError(errno.EPROTO, "what it says about itself can't be true")
        self.count = count
        self.lamps, self.levels = [], []
        self._request(0)  # the device moves on to the next lamp by itself (26.8.2). It is asked again if it did not
        for i in range(count):
            data = self._read(RESPONSE)
            if get(data, response[LAMP_ID]) != i:
                self._request(i)
                data = self._read(RESPONSE)
                if get(data, response[LAMP_ID]) != i:
                    raise OSError(errno.EPROTO, "it tells about another lamp than it was asked about")
            value = {usage: get(data, response[usage]) for usage in (X, Y, Z, PURPOSES, LATENCY, BINDING, PROGRAMMABLE)}
            if max(value[X], value[Y], value[Z]) > FARTHEST:
                raise OSError(errno.EPROTO, "what it says about its lamps can't be true")
            # A lamp with a fixed color ignores red, green and blue, and wants them to be zero (26.11.1).
            levels = [get(data, response[RED_LEVELS + c]) if c == GAIN - RED or value[PROGRAMMABLE] else 0 for c in range(4)]
            if any(level > channel.max & 0xFFFFFFFF for _, channels in self.layout.slots for channel, level in zip(channels, levels)):
                raise OSError(errno.EPROTO, "a lamp has more levels than a report can name")
            self.lamps.append(tuple(value[usage] for usage in (X, Y, Z, PURPOSES, LATENCY, BINDING, PROGRAMMABLE)))
            self.levels.append([min(level, 0xFFFF) for level in levels])
            if time.monotonic() - start > INTERROGATION:
                raise OSError(errno.ETIMEDOUT, "it took too long")
        self.shown = [None] * count

    def _autonomous(self, on):
        report = self.layout.reports[CONTROL]
        if not report[AUTONOMOUS].size:
            return  # the device has no lighting of its own (26.10.1)
        out = bytearray(report.size)
        out[0] = report.id
        put(out, report[AUTONOMOUS], int(on))
        self._send(out)

    def _take_over(self):
        self._autonomous(False)
        self.updated = self.refreshed = time.perf_counter()  # it wants its interval before the first update too (26.10.1)

    def frame(self, rgb):
        """Show one frame: 3 bytes of RGB for each lamp."""
        if len(rgb) != 3 * self.count:
            raise OSError(errno.EINVAL, "a frame of another size")
        everything = not self.taken or self.resend
        if not self.taken:
            self._take_over()
        self.taken = False  # until every report has gone out, so an error leads to a full resend
        self._update(rgb, everything)
        self.resend = False
        # After the frame and not before it, so that the pause falls between two frames. The next one sends everything.
        if time.perf_counter() - self.refreshed >= REFRESH:
            self._take_over()
            self.resend = True
        self.taken = True

    def _update(self, rgb, everything):
        changed = []
        for i, (lamp, levels) in enumerate(zip(self.lamps, self.levels)):
            color = rgb[3 * i:3 * i + 3]
            wanted = (*color, 255 if lamp[6] else max(color))
            now = tuple((value * level + 127) // 255 for value, level in zip(wanted, levels))
            if everything or now != self.shown[i]:
                changed.append(i)
            self.shown[i] = now
        if not changed:
            return
        while (left := self.updated + self.info[5] / 1e6 - time.perf_counter()) > 0:
            time.sleep(left)
        report, slots = self.layout.reports[UPDATE], self.layout.slots
        try:
            for start in range(0, len(changed), len(slots)):
                part = changed[start:start + len(slots)]
                out = bytearray(report.size)
                out[0] = report.id
                put(out, report[LAMP_COUNT], len(part))
                for (field, channels), lamp in zip(slots, part):
                    put(out, field, lamp)
                    for channel, value in zip(channels, self.shown[lamp]):
                        put(out, channel, value)
                put(out, report[FLAGS], COMPLETE if start + len(part) == len(changed) else 0)
                self._send(out)
        finally:
            self.updated = time.perf_counter()

    def release(self):
        """Give the lamps back to the device's own lighting. Without one, off is how it starts (26.11)."""
        self.taken = False
        if self.layout.reports[CONTROL][AUTONOMOUS].size:
            self._autonomous(True)
        else:
            self.frame(bytes(3 * self.count))


class LampArray(Light):
    map = "device"  # proof stays WRITTEN: this driver has not lit a real one yet

    def __init__(self, id, name, path):
        self.array, self.path, self.noted = Array(path), path, False
        self.device, cells = shape(id, name, self.array.info, self.array.lamps)
        self.belongs(families()["lamparray"])
        self.places = [3 * (row * self.device.columns + column) for row, column in cells]
        self.fps = max(1, min(self.fps, int(1e6 / max(self.array.info[5], 1))))
        self.lead = min(.5, max(lamp[4] for lamp in self.array.lamps) / 1e6)

    def draw(self, frame):
        if not self.noted:
            _note(self.device.id[:9], True)  # before it is taken over
            self.noted = True
        self.array.frame(b"".join([frame[i:i + 3] for i in self.places]))

    def release(self):
        number, handed = self.device.id[:9], False
        try:
            self.array.release()
            handed = True
        except OSError as error:  # unplugged, or it does not answer: the note on the disk stays, and give_back() tries again
            logging.debug("%s was not handed back: %s", number, error)
        finally:
            self.array.close()
            _open.pop(self.path, None)
            if handed and number not in _open.values():  # two can be of one model
                _note(number, False)


def _connected():
    """[(vendor:product, name, path, whether it is on USB), ...] of the LampArrays that Windows lists. Nothing is sent for this."""
    found = [(f"{entry['vendor_id']:04x}:{entry['product_id']:04x}",
              " ".join(filter(None, (entry.get("manufacturer_string"), entry.get("product_string")))), entry["path"], entry.get("bus_type") == 1)
             for entry in hid.enumerate() if entry.get("usage_page") == LIGHTING and entry.get("usage") == 1]
    return sorted(found, key=lambda one: one[2])


def _numbered():
    """The connected ones with an id for each, also if there are two of one model."""
    there = _connected()
    keep_ids(_ids, {(number, path): number for number, _, path, _ in there})
    return [(number, _ids[number, path], shown(name), path, usb) for number, name, path, usb in there]


def give_back(there=None):
    """Switch on the own lighting of what an app that was killed has left dark or in its last color. One that isn't connected waits for that.
    `there`: [(vendor:product, path), ...] if they are known already."""
    taken = _taken()
    if not taken:
        return
    for number, path in there if there is not None else [(number, path) for number, _, path, _ in _connected()]:
        if number not in taken or path in _open or time.monotonic() < _later.get((path, "back"), 0):
            continue
        try:
            array = Array(path)
            try:
                array.release()
            finally:
                array.close()
        except OSError:
            _later[path, "back"] = time.monotonic() + RETRY
        else:
            logging.info("%s has its own lighting back", number)
            if number not in _open.values():
                _note(number, False)


def find(known, options):
    there = _numbered()
    lights, why, apart = [], options.get("why", {}), families()["lamparray"]["apart"]
    for number, id, name, path, usb in there:
        if number in DEVICES or id in known or path in _open:  # one that the app has its own way for, or that is lit
            continue
        product = {"id": number, "name": name, "proof": "written"}  # this driver has lit no real device yet, so each waits to be switched on
        if number in apart:
            why[id] = NotReady(f"{name}: {apart[number]}")
            continue
        refused = untried.refusal(product, options)
        if refused:
            why[id] = refused
            continue
        until, before = _later.get(path, (0, None))
        if time.monotonic() < until:
            why[id] = before
            continue
        try:
            lights.append(LampArray(id, name, path))
            lights[-1].refused = partial(untried.refusal, product, options)
            _open[path] = number
        except OSError as error:
            why[id] = NotReady(f"{name} did not say where its lights are ({error.strerror})")
            _later[path] = time.monotonic() + RETRY, why[id]
    give_back([(number, path) for number, _, _, path, _ in there])  # what is not lit now
    if why and not lights:
        raise first(why)
    return lights


if __name__ == "__main__":
    for _, id, name, path, _ in _numbered():
        light = LampArray(id, name, path)
        print(f"{name} ({id}): {light.array.info[0]} lamps, {light.device.width:g} x {light.device.height:g} mm, "
              f"{light.array.info[5] / 1000:g} ms between updates")
        for led in light.device.leds:
            print(f"  row {led.row} column {led.column}: " + ", ".join(f"{x:g} x {y:g} mm" for x, y in led.points))
        light.array.close()
