#!/usr/bin/env python3
"""Check the Windows backend for HID LampArray devices, against simulated ones.

    python tests/lamparray_windows_check.py

A stand-in takes the place of the `hid` package before anything else is loaded, so no real device is opened or listed. The devices
have the real descriptors of tests/support/lamp_descriptors.json, put together again the way hidapi does it on Windows (as_windows below,
written after windows/hidapi_descriptor_reconstruct.c of libusb/hidapi). Where the fields of their reports are was counted by hand,
not with the code that is checked. Nothing here says how Windows or a real device behave.

Pass criteria, written before the first run:
 described  the six real descriptors, also as Windows gives them, have the reports and the number of places that native/lamparray.c finds
 places     colors for three lamps are the same bytes that tests/lamparray_check.py expects of the C driver, on a BlackWidow V4 and a Legion
 refused    keys, a mouse, a second LampArray, a range of usages and a cut description are refused; 3000 damaged ones raise only OSError
 only       of reports that are wrong in one way, and of 20000 random ones, nothing passes but the three reports; nothing else is sent
 find       the map comes from the device; only LampArrays are opened; finding one sends only the question which lamp to tell about
 draw       every lamp has the color of its place; the device's own lighting is off first; the same frame sends nothing, one changed
            lamp one report; after a second all of it is sent again; the device's time between updates is kept
 release    its own lighting is on again and nothing is sent after that; one without its own lighting is left dark
 noted      the number is on the disk before it is taken over, gone after it was handed back, and stays if that failed
 back       what a crash left is handed back with no color, also if it must not be lit now; if that fails, not again for 30 s; one that
            is lit is left alone, and one that is not there stays on the disk
 asked      on USB it is lit; over Bluetooth, on another bus or an unknown one it waits until the user switched it on, and is given
            back when taken off that list
 left       the app's own devices, lit ones and those that are known to ignore colors are not opened
 alike      two of one model have an id each, which the second keeps when the first is unplugged; only one handle for each
 trouble    not opened or mute: NotReady, not asked again for 30 s. Unplugged: OSError from draw(), and release() raises nothing. An
            answer about another lamp is asked again
 hub        through the hub the lamps get their colors, and get their own lighting back at the end
"""
import errno
import json
import os
import random
import sys
import tempfile
import time
import types
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent.parent
TEMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
# Never the files or the locks of the user's own V4 Lighting.
os.environ.update(LOCALAPPDATA=TEMP.name, XDG_CONFIG_HOME=TEMP.name, XDG_RUNTIME_DIR=TEMP.name, V4_DATA=TEMP.name, V4_INSTANCE="lamps")

PLUGGED, OPENED, results = {}, [], []  # {path: Fake}, [path of every open]
OTHER = {"path": b"\\\\?\\hid#vid_239a&pid_80ce&col01", "vendor_id": 0x239A, "product_id": 0x80CE, "usage_page": 1, "usage": 6, "bus_type": 1,
         "manufacturer_string": "Maker", "product_string": "Keys"}


class Handle:
    """hid.device() of the hidapi package."""
    def __init__(self):
        self.fake = None

    def open_path(self, path):
        OPENED.append(path)
        if path not in PLUGGED or PLUGGED[path].refuses:
            raise OSError("open failed")
        self.fake = PLUGGED[path]
        self.fake.handles += 1

    def close(self):
        if self.fake:
            self.fake.handles -= 1
        self.fake = None

    def _there(self):
        if not self.fake:
            raise ValueError("not open")
        return self.fake

    def get_report_descriptor(self):
        return list(self._there().descriptor)

    def get_feature_report(self, number, most):
        return list(self._there().answer(number, most))

    def send_feature_report(self, report):
        return self._there().take(bytes(report))


fake_hid = types.ModuleType("hid")
fake_hid.device = Handle
fake_hid.enumerate = lambda vendor=0, product=0: [dict(OTHER)] + [dict(fake.entry) for fake in PLUGGED.values()]
sys.modules["hid"] = fake_hid

sys.path.insert(0, str(HERE))
from v4.core import secrets  # noqa: E402
from v4.core.layout import NAMES  # noqa: E402
from v4.devices import base  # noqa: E402
from v4.devices.backends import lamparray_windows as windows  # noqa: E402
from v4.devices.hub import Hub  # noqa: E402

assert windows.hid is fake_hid and secrets.folder().is_relative_to(Path(TEMP.name))
windows.untried.running = lambda old=0: []  # not the programs that run on this computer


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<10} {detail}", flush=True)


def problem(job):
    try:
        return job()
    except (base.NotReady, OSError) as error:
        return error


# The descriptors

def items(data):
    at = 0
    while at < len(data):
        size = (0, 1, 2, 4)[data[at] & 3]
        yield data[at] & 0xFC, data[at + 1:at + 1 + size]
        at += 1 + size


def item(kind, value, signed=False):
    for size, code in ((1, 1), (2, 2), (4, 3)):
        if -(1 << 8 * size - 1) <= value < 1 << (8 * size - 1) if signed else value < 1 << 8 * size:
            return bytes([kind | code]) + value.to_bytes(size, "little", signed=signed)


def as_windows(data):
    """The LampArray collection of a descriptor, written the way hidapi writes what Windows kept of it: one "capability" for each usage,
    equal neighbors in one item again, gaps as constants, a report filled up to a whole byte."""
    page = low = high = size = count = number = depth = 0
    ours, usages, nodes, bits = False, [], [], {}
    for kind, raw in items(data):
        value = int.from_bytes(raw, "little")
        if kind == 0x04:
            page = value
        elif kind == 0x14:
            low = int.from_bytes(raw, "little", signed=True)
        elif kind == 0x24:
            high = int.from_bytes(raw, "little", signed=True)
        elif kind == 0x74:
            size = value
        elif kind == 0x84:
            number = value
        elif kind == 0x94:
            count = value
        elif kind == 0x08:
            usages.append((page, value) if len(raw) < 4 else (value >> 16, value & 0xFFFF))
        elif kind == 0xA0:
            ours = ours or not depth and usages[-1] == (0x59, 1)
            if ours:
                nodes.append(("open", *usages[-1], value))
            depth, usages = depth + 1, []
        elif kind == 0xC0:
            depth -= 1
            if ours:
                nodes.append(("close",))
            ours = ours and depth > 0
        elif kind in (0x80, 0x90, 0xB0):
            report = kind, number
            at = bits.get(report, 0)
            for i, (of, usage) in enumerate(usages[:count]):
                many = 1 if i < len(usages) - 1 else count - i  # the last usage stands for all that is left
                if ours:
                    nodes.append(("field", kind, number, of, usage, low, high, size, value, many, at))
                at += size * many
            bits[report] = bits.get(report, 0) + size * count
            usages = []
    # gaps, and the padding at the end of each report
    filled, last = [], {}
    for node in nodes:
        if node[0] == "field":
            kind, number, at = node[1], node[2], node[10]
            if (kind, number) in last and at > last[kind, number][1]:
                filled.append(("gap", kind, at - last[kind, number][1]))
            last[kind, number] = node, at + node[7] * node[9]
        filled.append(node)
    for node, end in last.values():
        if end % 8:
            filled.insert(filled.index(node) + 1, ("gap", node[1], 8 - end % 8))
    out, page, number, waiting = b"", 0, 0, 0
    for here, node in enumerate(filled):
        if node[0] == "open":
            if node[1] != page:
                page = node[1]
                out += item(0x04, page)
            out += item(0x08, node[2]) + item(0xA0, node[3])
        elif node[0] == "close":
            out += b"\xc0"
        elif node[0] == "gap":
            _, kind, gap = node
            out += (item(0x74, 8) + item(0x94, gap // 8) if not gap % 8 else item(0x74, gap) + item(0x94, 1)) + item(kind, 3)
        else:
            _, kind, report, of, usage, low, high, size, flags, many, _ = node
            if report != number:
                number = report
                out += item(0x84, number)
            if of != page:
                page = of
                out += item(0x04, page)
            out += item(0x08, usage)
            after = filled[here + 1]
            if after[0] == "field" and after[1:4] == (kind, report, of) and after[5:9] == (low, high, size, flags) and many == after[9] == 1:
                waiting += 1
                continue
            out += item(0x14, low, True) + item(0x24, high, True) + item(0x74, size) + item(0x94, many + waiting) + item(kind, flags)
            waiting = 0
    return out


REAL = {entry["name"]: bytes.fromhex(entry["descriptor"]) for entry in json.loads((HERE / "tests/support/lamp_descriptors.json").read_text())}


def real(part):
    data, = [data for name, data in REAL.items() if part in name]
    return data


# Counted by hand: the number of the first report, whether there is an intensity, lamps that an update names, and places that can be used
MAPS = {"volume keys": (1, False, 8, 8), "ASUS": (65, True, 8, 8), "five-zone": (1, True, 8, 8), "75%": (1, False, 8, 8),
        "Legion": (1, True, 8, 2), "IntelliMouse": (49, True, 1, 1)}


# The simulated device

class Fake:
    def __init__(self, part="Legion", lamps=3, path="a", bus=1, vendor=0x239A, product=0x80CE, kind=6, interval=2000, control=True):
        self.first, self.gain, self.ids, self.slots = MAPS[part]
        data = as_windows(real(part))
        if not control:  # without the collection of the control report
            mode = data.index(bytes.fromhex("0970a102"))
            data = data[:mode] + data[data.index(b"\xc0", mode) + 1:]
        self.descriptor, self.kind, self.interval = data, kind, interval
        self.path = f"\\\\?\\hid#{path}&col02".encode()
        self.entry = {"path": self.path, "vendor_id": vendor, "product_id": product, "usage_page": 0x59, "usage": 1, "bus_type": bus,
                      "manufacturer_string": "Maker", "product_string": "Maker Light  Bar"}
        self.lamps = [dict(x=3000 + 9000 * i, y=8000, latency=4000, key=0, levels=(255, 255, 255, 1), programmable=1) for i in range(lamps)]
        self.own, self.colors, self.waiting, self.next = control, [(0, 0, 0, 0)] * lamps, {}, 0
        self.sent, self.wrong, self.handles = [], [], 0
        self.gone = self.mute = self.refuses = False
        self.skip = None  # a lamp that it passes over once
        PLUGGED[self.path] = self

    def answer(self, number, most):
        if self.gone or self.mute:
            raise OSError("read error")
        def le(value, size):
            return value.to_bytes(size, "little")
        if number == self.first:  # attributes
            data = le(number, 1) + le(len(self.lamps), 2) + b"".join(le(v, 4) for v in (70_000, 55_000, 1000, self.kind, self.interval))
        elif number == self.first + 2:  # one lamp, and on to the next
            if self.next == self.skip:
                self.next, self.skip = self.next + 1, None
            i, lamp = self.next, self.lamps[min(self.next, len(self.lamps) - 1)]
            self.next = min(i + 1, len(self.lamps) - 1)
            data = le(number, 1) + le(i, 2) + b"".join(le(v, 4) for v in (lamp["x"], lamp["y"], 0, lamp["latency"], 1))
            data += bytes(lamp["levels"][:3 + self.gain]) + bytes([lamp["programmable"], lamp["key"]])
        else:
            self.wrong.append(f"asked for report {number}")
            raise OSError("read error")
        return data[:most]

    def take(self, report):
        if self.gone:
            return -1
        self.sent.append((time.perf_counter(), report))
        number = report[0]
        if number == self.first + 1 and len(report) == 3:  # which lamp to tell about
            self.next = int.from_bytes(report[1:], "little")
        elif number == self.first + 5 and len(report) == 2 and report[1] <= 1:
            self.own = bool(report[1])
        elif number == self.first + 3:
            colors, stride = 3 + 2 * self.ids, 3 + self.gain
            count, flags = report[1], report[2]
            if len(report) != colors + stride * self.ids or not 0 < count <= self.slots or flags > 1 or self.own:
                self.wrong.append(report.hex())
                return len(report)
            for i in range(count):
                lamp = int.from_bytes(report[3 + 2 * i:5 + 2 * i], "little")
                color = tuple(report[colors + stride * i:colors + stride * (i + 1)]) + (0,) * (not self.gain)
                if lamp >= len(self.lamps) or any(c > most for c, most in zip(color, self.lamps[lamp]["levels"])):
                    self.wrong.append(report.hex())
                else:
                    self.waiting[lamp] = color
            if flags:
                for lamp, color in self.waiting.items():
                    self.colors[lamp] = color
                self.waiting = {}
        else:
            self.wrong.append(report.hex())
        return len(report)

    def reports(self, since=0):
        return [report for _, report in self.sent[since:]]


def clear():
    """No device, and a backend that knows nothing: as after a new start."""
    for path in list(windows._open):
        windows._open.pop(path)
    for light in LIGHTS:
        light.array.close()
    LIGHTS.clear(), PLUGGED.clear(), OPENED.clear(), windows._later.clear(), windows._ids.clear()
    (secrets.folder() / "lamps.json").unlink(missing_ok=True)


LIGHTS = []


def look(known=(), **options):
    options.setdefault("untried", ["239a:80ce"])  # switched on by the user: else none is lit
    why = {}
    try:
        found = windows.find(set(known), {**options, "why": why})
    except base.NotReady:
        found = []
    LIGHTS.extend(found)
    return found, {id: str(reason) for id, reason in why.items()}


def noted():
    return sorted(secrets.read("lamps.json").get("taken", []))


def frame(light, n=1):
    return bytes((i * 7 + n * 31) & 255 for i in range(3 * light.device.rows * light.device.columns))


def right(light, fake, n):
    """Whether every lamp has the color of its place, and as much intensity as the device wants for it."""
    wanted = []
    for place in light.places:
        r, g, b = frame(light, n)[place:place + 3]
        wanted.append((r, g, b, 1 if fake.gain else 0))
    return fake.colors == wanted and not fake.wrong


# described
sizes, wrong = {}, []
for name, data in REAL.items():
    first_id, gain, ids, slots = next(value for part, value in MAPS.items() if part in name)
    wanted = [23, 3, 28 + gain, 3 + 2 * ids + (3 + gain) * ids, 2], slots
    forms = [as_windows(data)] + ([data] if "IntelliMouse" not in name and "ASUS" not in name and "volume" not in name else [])
    for form in forms:
        layout = problem(lambda: windows.parse(form))
        got = layout if isinstance(layout, OSError) else ([layout.reports[k].size for k in (2, 32, 34, 80, 112)], len(layout.slots))
        wrong += [(name, got, wanted)] * (got != wanted)
check("described", not wrong and len(REAL) == 6, f"{len(REAL)} descriptors, wrong: {wrong}")

# places
def three(part):
    """What goes out for three lamps with 255 levels, each report filled up to 64 bytes."""
    layout, sent = windows.parse(as_windows(real(part))), []
    array = windows.Array.__new__(windows.Array)
    array.layout, array.count, array.taken, array.resend, array.refreshed = layout, 3, False, False, 0.
    array.info, array.lamps, array.levels = (3, 0, 0, 0, 1, 0), [(0, 0, 0, 0, 0, 0, 1)] * 3, [[255, 255, 255, 1]] * 3
    array.shown, array.updated = [None] * 3, 0.
    array.device = types.SimpleNamespace(send_feature_report=lambda report: sent.append(report) or len(report))
    real_refresh, windows.REFRESH = windows.REFRESH, 3600
    array.frame(bytes(range(1, 10)))
    windows.REFRESH = real_refresh
    return b"".join(report.ljust(64, b"\0") for report in sent).ljust(256, b"\0")


razer = three("volume keys") == (b"\6\0".ljust(64, b"\0") + (b"\4\3\1" + b"\0\0\1\0\2\0".ljust(16, b"\0") + bytes(range(1, 10))).ljust(64, b"\0")).ljust(256, b"\0")
legion = three("Legion") == (b"\6\0".ljust(64, b"\0") + (b"\4\2\0" + b"\0\0\1\0".ljust(16, b"\0") + b"\1\2\3\1\4\5\6\1").ljust(64, b"\0")
                             + (b"\4\1\1" + b"\2\0".ljust(16, b"\0") + b"\7\10\11\1").ljust(64, b"\0")).ljust(256, b"\0")
check("places", razer and legion, f"without intensity {razer}, two of eight {legion}")

# refused
KEYBOARD = bytes.fromhex("05010906a101050719e029e715002501750195088102950175088101190029651500256575089506 8100c0".replace(" ", ""))
MOUSE = bytes.fromhex("05010902a1010901a100050919012905150025017501950581029501750381010930093116008026ff7f751095028106c0c0")
LAMP = as_windows(real("five-zone"))
BAD = {"nothing": b"", "keyboard": KEYBOARD, "keys after": LAMP + KEYBOARD, "keys before": KEYBOARD + LAMP, "mouse": LAMP + MOUSE,
       "two": LAMP + LAMP, "a range": LAMP[:-1] + bytes.fromhex("19512953 b102c0".replace(" ", "")), "cut": LAMP + bytes.fromhex("050c09"),
       "half": LAMP[:len(LAMP) // 2]}
passed = [name for name, data in BAD.items() if not isinstance(problem(lambda: windows.parse(data)), OSError)]
chance, kept, crashed = random.Random(1), 0, []
for i in range(3000):
    data = bytearray([*REAL.values(), *map(as_windows, REAL.values())][i % 12])
    for _ in range(chance.randint(1, 3)):
        at = chance.randrange(len(data))
        data[at:at + chance.choice((0, 1, 1))] = bytes(chance.choice((chance.randrange(256), 5, 7, 9, 1, 6)) for _ in range(chance.choice((0, 1, 1, 2))))
    try:
        windows.parse(bytes(data))
        kept += 1
    except OSError:
        pass
    except Exception as error:
        crashed.append((repr(error), bytes(data).hex()))
check("refused", not passed and not crashed, f"passed: {passed}; {kept} of 3000 damaged ones still followed, others raised: {crashed[:1]}")

# only
clear()
fake = Fake("five-zone", lamps=10)
array = windows.Array(fake.path)
def update(count=2, flags=1, ids=(0, 1), colors=(255, 0, 0, 1) * 2, tail=b""):
    out = bytearray(51)
    out[:3] = 4, count, flags
    for i, lamp in enumerate(ids):
        out[3 + 2 * i:5 + 2 * i] = lamp.to_bytes(2, "little")
    out[19:19 + len(colors)] = bytes(colors)
    out[51 - len(tail):] = tail
    return bytes(out)


GOOD = [b"\x02\x09\x00", b"\x06\x00", b"\x06\x01", update()]
WRONG = {"attributes": bytes([1]) + bytes(22), "response": bytes([3]) + bytes(28), "range update": bytes([5]) + bytes(9), "maker": bytes([7]) + bytes(63),
         "no number": bytes(3), "longer": b"\x06\x01\x00", "shorter": b"\x02\x01", "lamp 10": b"\x02\x0a\x00", "mode 2": b"\x06\x02",
         "count 0": update(0), "count 9": update(9), "flags 2": update(flags=2), "same lamp": update(ids=(1, 1)), "lamp 10 updated": update(ids=(0, 10)),
         "intensity 2": update(colors=(0, 0, 0, 2) * 2), "a third color": update(colors=(1, 1, 1, 1) * 3), "a third id": update(ids=(0, 1, 2)),
         "the last byte": update(tail=b"\x01"), "empty": b""}
ok = [report for report in GOOD if array.allowed(report)] == GOOD
passed = [name for name, report in WRONG.items() if array.allowed(report)]
before = len(fake.sent)
for report in WRONG.values():
    error = problem(lambda: array._send(report))
    ok = ok and isinstance(error, OSError) and error.errno == errno.EPERM
others = 0
for i in range(20000):
    report = bytearray(chance.choice(GOOD + list(WRONG.values())[:-1]))
    for _ in range(chance.randint(1, 4)):
        report[chance.randrange(len(report))] = chance.choice((0, 1, 2, 9, 10, 255, chance.randrange(256)))
    others += array.allowed(bytes(report)) and (report[0], len(report)) not in ((2, 3), (4, 51), (6, 2))
array.close()
check("only", ok and not passed and len(fake.sent) == before and not others, f"passed: {passed}, others: {others}")

# find
clear()
fake = Fake("five-zone", lamps=3, kind=1)
for lamp, (x, y, key) in zip(fake.lamps, ((60_000, 45_000, 4), (20_000, 10_000, 0x29), (66_000, 44_000, 0))):
    lamp.update(x=x, y=y, key=key)
(light,), _ = look()
d = light.device
cells = [(led.row, led.column) for led in d.leds]
check("find", (d.id, d.name, d.kind, d.width, d.height) == ("239a:80ce", "Maker Light Bar", "keyboard", 70, 55)
      and sorted(cells) == sorted([NAMES["A"], NAMES["Esc"], (6, 0)]) and light.map == "device" and light.proof == base.WRITTEN
      and light.fps == 60 and light.lead == .004 and fake.reports() == [b"\2\0\0"] and fake.own and OPENED == [fake.path] and not noted(),
      f"{d.name}, {d.kind}, {d.width:g} x {d.height:g} mm, {cells}, {light.fps} fps, sent {[r.hex() for r in fake.reports()]}")

# draw
light.draw(frame(light, 1))
first_ok = right(light, fake, 1) and fake.reports()[1] == b"\6\0" and not fake.own
count = len(fake.sent)
light.draw(frame(light, 1))
same = len(fake.sent) - count
changed = bytearray(frame(light, 1))
changed[light.places[2]] ^= 255
light.draw(bytes(changed))
one = fake.reports(count)
start, count = time.perf_counter(), len(fake.sent)
fake.interval, light.array.info = 20_000, (*light.array.info[:5], 20_000)
light.array.refreshed = time.perf_counter() + 3600  # not now
for n in range(2, 22):
    light.draw(frame(light, n))
    first_ok = first_ok and right(light, fake, n)
took = time.perf_counter() - start
light.array.refreshed = 0.
light.draw(frame(light, 22))
count = len(fake.sent)
light.draw(frame(light, 22))
again = fake.reports(count)
check("draw", first_ok and not same and len(one) == 1 and one[0][1] == 1 and .38 <= took < 1.5 and len(again) == 1 and again[0][1] == 3,
      f"right {first_ok}, same frame {same} reports, one lamp {len(one)}, 20 frames at 20 ms {took:.2f} s, after a second {[r[:3].hex() for r in again]}")

# release
count = len(fake.sent)
light.release()
freed = windows.Array(fake.path)
freed.close()
handed = fake.reports(count)[0] == b"\6\1" and fake.own and not fake.handles
late = problem(lambda: light.draw(frame(light, 30)))
clear()
fake = Fake("five-zone", control=False)
(light,), _ = look()
light.draw(frame(light, 1))
light.release()
check("release", handed and isinstance(late, OSError) and fake.colors == [(0, 0, 0, 1)] * 3 and not fake.wrong and not fake.handles,
      f"handed back {handed}, after it {late}, without own lighting {fake.colors}")

# noted
clear()
fake = Fake()
(light,), _ = look()
before, seen, real_take = noted(), [], fake.take
fake.take = lambda report: (seen.append(noted()), real_take(report))[1]
light.draw(frame(light))
light.release()
after, drawn = noted(), seen[:]
(light,), _ = look()
light.draw(frame(light))
fake.gone = True
light.release()
check("noted", before == [] and len(drawn) == 4 and all(one == ["239a:80ce"] for one in drawn) and after == [] and noted() == ["239a:80ce"] and not fake.handles,
      f"before {before}, at its {len(drawn)} reports {drawn}, after {after}, after a failure {noted()}")


# back
def crash():
    """As if the service was killed: nothing is handed back, and the next one knows nothing."""
    for light in LIGHTS:
        light.array.close()  # Windows closes the handles and the lock of a process that ends
    LIGHTS.clear(), windows._open.clear(), windows._later.clear(), OPENED.clear()


def lit_and_crashed():
    clear()
    fake = Fake()
    (light,), _ = look()
    light.draw(frame(light))
    crash()
    return fake, len(fake.sent)


fake, count = lit_and_crashed()
windows.give_back()
given = [r.hex() for r in fake.reports(count) if r[0] != 2], fake.own, noted(), fake.handles
fake, count = lit_and_crashed()
fake.refuses = True
windows.give_back(), windows.give_back()
failed = len(OPENED), noted()
fake, count = lit_and_crashed()
del PLUGGED[fake.path]
windows.give_back()
gone = OPENED[:], noted()
PLUGGED[fake.path] = fake
found, why = look(untried=[])  # switched off again: not lit
refused = found, fake.own, noted()
clear()
fake = Fake()
(light,), _ = look()
light.draw(frame(light))
count = len(fake.sent)
windows.give_back(), look({light.device.id})
alone = len(fake.sent) - count, fake.own, noted()
check("back", given == (["0601"], True, [], 0) and failed == (1, ["239a:80ce"]) and gone == ([], ["239a:80ce"]) and refused == ([], True, [])
      and alone == (0, False, ["239a:80ce"]), f"after a crash {given}, failed twice {failed}, not there {gone}, not to be lit {refused}, lit {alone}")

# asked
clear()
for i, bus in enumerate((1, 2, 3, 0)):
    Fake(path=f"bus{i}", bus=bus, product=0x0001 + i)
found, why = look(untried=[])
ids = [light.device.id for light in found]  # none: this driver has lit no real device yet, on any bus
[light.release() for light in found]
windows._ids.clear()
found, why_on = look(untried=["239a:0001", "239a:0002", "239a:0003", "239a:0004"])
on = sorted(light.device.id for light in found)
reasons = [light.refused() for light in found]
for light in found:
    light.refused.args[1]["untried"] = []  # taken off the list
withdrawn = [light.device.id for light in found if light.refused()]
check("asked", ids == [] and sorted(why) == ["239a:0001", "239a:0002", "239a:0003", "239a:0004"] and all("nobody has tried" in r for r in why.values())
      and on == ["239a:0001", "239a:0002", "239a:0003", "239a:0004"] and not why_on and reasons == [None] * 4
      and sorted(withdrawn) == ["239a:0001", "239a:0002", "239a:0003", "239a:0004"], f"lit {ids}, waiting {sorted(why)}, switched on {on}, given back {sorted(withdrawn)}")

# left
clear()
Fake(path="own", vendor=0x1532, product=0x0287), Fake(path="apart", vendor=0x048D, product=0xC193), Fake(path="known", product=0x0009)
found, why = look({"239a:0009"}, untried=["048d:c193"])
check("left", not found and not OPENED and list(why) == ["048d:c193"], f"opened {OPENED}, {why}")

# alike
clear()
a, b = Fake(path="a"), Fake(path="b")
found, _ = look()
ids = [light.device.id for light in found]
double = problem(lambda: windows.Array(a.path))
for light in found:
    light.draw(frame(light))
found[0].release()
both = noted()
del PLUGGED[a.path]
windows._ids.pop(("239a:80ce", a.path), None)
kept = look(ids[1:])[0], [id for (_, path), id in windows._ids.items() if path == b.path]
found[1].release()
check("alike", ids == ["239a:80ce", "239a:80ce#2"] and isinstance(double, OSError) and double.errno == errno.EBUSY and both == ["239a:80ce"]
      and kept == ([], ["239a:80ce#2"]) and noted() == [], f"{ids}, a second handle: {double}, noted while one is lit {both}, then {noted()}")

# trouble
clear()
fake = Fake()
fake.refuses = True
(_, why), tried = look(), len(OPENED)
_, then = look()
refused = why == then and "did not say" in why["239a:80ce"] and len(OPENED) == tried == 1
fake.refuses, fake.mute = False, True
windows._later.clear()
_, why = look()
mute = "did not say" in why["239a:80ce"] and not fake.handles and fake.own
fake.mute, fake.skip = False, 1
windows._later.clear()
(light,), _ = look()
asked_again = fake.reports()[-2:]
fake.gone = True
gone = problem(lambda: light.draw(frame(light)))
quiet = problem(light.release)
fake.gone = False
(back,), _ = look()
check("trouble", refused and mute and asked_again == [b"\2\0\0", b"\2\1\0"] and isinstance(gone, OSError) and quiet is None and back.device.id == "239a:80ce",
      f"refused {refused}, mute {mute}, asked again {[r.hex() for r in asked_again]}, unplugged {gone}")

# hub
clear()
fake = Fake("volume keys", lamps=10)
hub = Hub({"untried": {"on": ["239a:80ce"]}}, {"lamparray_windows": windows.find})
until = time.monotonic() + 5
while time.monotonic() < until and not hub.devices:
    time.sleep(.02)
device, = hub.devices
places = [3 * (led.row * device.columns + led.column) for led in device.leds]
for n in range(30):
    picture = bytes((i * 7 + n * 31) & 255 for i in range(3 * device.rows * device.columns))
    hub.draw({device.id: picture})
    time.sleep(1 / 60)
time.sleep(.2)
lights, colors = hub.lights(), [(*picture[i:i + 3], 0) for i in places]
ok = fake.colors == colors and not fake.own and not fake.wrong
hub.close()
until = time.monotonic() + 10  # close() itself waits 2 s; a busy disk can hold up the note for longer
while time.monotonic() < until and (fake.handles or noted()):
    time.sleep(.05)
check("hub", ok and lights[device.id]["map"] == "device" and lights[device.id]["by"] == "lamparray_windows" and fake.own and not fake.handles and noted() == [],
      f"colors {ok}, handed back {fake.own}, {lights[device.id]['name']}: {lights[device.id]['state']}")

print("Windows LampArray check:", "PASS" if all(results) else "FAIL")
clear()
TEMP.cleanup()
sys.exit(not all(results))
