"""What the computer says about itself, for core/signals.py: from the files of Linux in /proc and /sys, or documented calls of Windows. It only
reads. What a system does not offer is absent: on Windows no temperature is, and on Linux nothing about an NVIDIA card with NVIDIA's driver.

    sensors = Sensors()
    sensors.want({"cpu"})     from now on, on a thread of its own, twice a second; want(()) ends that
    sensors.values            {"cpu": 37.5}

hardware() gives every temperature and every speed of a fan or a pump that Linux has in hwmon, each under a name that stays.
"""
import ctypes
import hashlib
import logging
import os
import re
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path

from ..core import signals
from . import battery, focus

PROC, SYS = Path("/proc"), Path("/sys")
EVERY = .5  # seconds between two readings
WINDOWS = sys.platform == "win32"


def fullscreen(source):
    """1 while the window in front fills the screen, as a film or a game does. Linux says it on X11 only."""
    if not hasattr(source, "filled"):
        source.filled = focus.watch()[2]
    return float(source.filled())


def _text(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:  # not there, or the part sleeps
        return ""


def _number(path):
    try:
        return float(_text(path))
    except ValueError:
        return None


# Per file of hwmon (Documentation/hwmon/sysfs-interface): unit, what one of it is in the file, and between which a value can be true
HWMON = {"temp": ("°C", 1000, -40, 150), "fan": ("rpm", 1, 0, 40000)}
# What the kernel numbers as it finds it, so a restart may deal it anew: a part of a path below /sys/devices, and what stays of it
COUNTED = [(re.compile(pattern), kept) for pattern, kept in (
    (r"([0-9A-F]{4}:[0-9A-F]{4}:[0-9A-F]{4})\.[0-9A-F]{4}", r"\1"),  # a HID device: bus, maker, product
    (r"(usb|i2c-|host|nvme)\d+", r"\1"),
    (r"\d+-([0-9a-f]{4})", r"\1"),  # a chip on an I2C bus: its address stays
    (r"\d+-(\d+(?:\.\d+)*(?::\d+\.\d+)?)", r"\1"),  # a USB port, without the number of its bus
    (r"(target)?\d+((?::\d+){2,3})", r"\1\2"),  # SCSI, without the number of the host
    (r"(.+)\.\d+\.auto", r"\1"),
    (r"hwmon\d*", ""))]


def _place(chip):
    """Where a chip of hwmon sits, without what a restart may number anew."""
    device = chip / "device"
    parts = os.path.relpath((device if device.exists() else chip).resolve(), (SYS / "devices").resolve()).split(os.sep)
    for i, one in enumerate(parts):
        for pattern, kept in COUNTED:
            if found := pattern.fullmatch(one):
                parts[i] = found.expand(kept)
                break
    return "/".join(filter(None, parts))


def _value(chip, kind, number, scale, low, high):
    """None for no reading: the file is gone or holds no number, the driver says the sensor is at fault, or the number can't be true."""
    if _text(chip / f"{kind}{number}_fault") == "1":
        return None
    try:
        value = int(_text(chip / f"{kind}{number}_input")) / scale
    except (ValueError, OverflowError):
        return None
    return value if low <= value <= high else None


def hour():
    """The time of day in hours, in steps of five minutes, so that whoever follows it can rest in between."""
    now = time.localtime()
    return now.tm_hour + now.tm_min // 5 / 12


class Linux:
    """Each function gives a number or None. Load and rate are counted since the reading before, so the first gives None."""
    def __init__(self):
        self.before = {}

    def _since(self, name, *counts):
        """How much each of these counters grew since the last call, or None."""
        before, self.before[name] = self.before.get(name), counts
        grown = before and len(before) == len(counts) and [now - then for now, then in zip(counts, before)]
        return grown if grown and min(grown) >= 0 else None

    def cpu(self):
        # user, nice, system, idle, iowait, irq, softirq, steal. What comes after is part of user and nice already: proc(5)
        counts = [int(n) for n in _text(PROC / "stat").partition("\n")[0].split()[1:9]]
        grown = self._since("cpu", *counts) if len(counts) == 8 else None
        return 100 * (1 - (grown[3] + grown[4]) / sum(grown)) if grown and sum(grown) else None

    def memory(self):
        said = dict(line.split(":", 1) for line in _text(PROC / "meminfo").splitlines() if ":" in line)
        if not {"MemTotal", "MemAvailable"} <= said.keys():
            return None
        whole, free = (int(said[name].split()[0]) for name in ("MemTotal", "MemAvailable"))
        return 100 * (1 - free / whole)

    def cpu_temperature(self):
        for chip in (SYS / "class/hwmon").glob("hwmon*"):
            if _text(chip / "name") in ("coretemp", "k10temp", "zenpower", "cpu_thermal"):
                said = {_text(path.with_name(path.name.replace("_input", "_label"))): _number(path) for path in sorted(chip.glob("temp*_input"))}
                known = {label: value for label, value in said.items() if value is not None}
                whole = [value for label, value in known.items() if label.startswith(("Package id", "Tdie"))]
                if known:
                    return max(whole or known.values()) / 1000
        zones = [_number(zone / "temp") for zone in (SYS / "class/thermal").glob("thermal_zone*") if _text(zone / "type").startswith(("x86_pkg_temp", "cpu"))]
        return max((value / 1000 for value in zones if value is not None), default=None)

    @staticmethod
    def _cards(what):
        """The largest of what the graphics cards say. One that sleeps is not asked, as that could wake it."""
        cards = [card / "device" for card in (SYS / "class/drm").glob("card[0-9]*") if "-" not in card.name]
        found = [_number(path) for card in cards if _text(card / "power/runtime_status") != "suspended" for path in card.glob(what)]
        return max((value for value in found if value is not None), default=None)

    def gpu(self):
        return self._cards("gpu_busy_percent")

    def gpu_temperature(self):
        found = self._cards("hwmon/hwmon*/temp1_input")
        return None if found is None else found / 1000

    def network(self):
        # Of real devices only: what goes through a tunnel or a bridge goes through one of these too
        real = [one / "statistics" for one in sorted((SYS / "class/net").glob("*")) if (one / "device").exists()]
        counts = [_number(one / name) for one in real for name in ("rx_bytes", "tx_bytes")]
        grown = self._since("network", time.monotonic(), *counts) if counts and None not in counts else None
        return sum(grown[1:]) * 8 / 1e6 / grown[0] if grown and grown[0] else None

    battery = staticmethod(battery.level)
    fullscreen = fullscreen
    hour = staticmethod(hour)

    def hardware(self, wanted=None):
        """[{"name", "device", "label", "unit", "value"}] of every temperature and every speed of a fan or pump. "name" is a signal, see
        core/signals.py, and stays over restarts. "value": a number, or None for no reading. With `wanted`, a set of names, only those are read."""
        chips = sorted((_place(chip), name, chip) for chip in (SYS / "class/hwmon").glob("hwmon*") if (name := _text(chip / "name")))
        many, met, found = [name for _, name, _ in chips], {}, []
        for place, name, chip in chips:
            met[name, place] = met.get((name, place), 0) + 1  # two that can't be told apart by their place: by their order
            met[name] = met.get(name, 0) + 1
            device = f"{name} {met[name]}" if many.count(name) > 1 else name
            where = hashlib.sha1(f"{place}#{met[name, place]}".encode()).hexdigest()[:8]
            start = f"{signals.HARDWARE}{re.sub('[^a-z0-9_-]', '-', name.lower())[:16]}.{where}."
            asleep = _text(chip / "device/power/runtime_status") == "suspended"  # not asked, as that could wake it
            labels = []
            for kind, (unit, scale, low, high) in HWMON.items():
                numbers = [int(at[1]) for path in chip.glob(f"{kind}*_input") if (at := re.fullmatch(rf"{kind}(\d+)_input", path.name))]
                for number in sorted(numbers):
                    label = _text(chip / f"{kind}{number}_label") or f"{'temperature' if kind == 'temp' else 'fan'} {number}"
                    # aquacomputer_d5next has flow and more among its fans, with the unit in the label: "Flow speed [dL/h]"
                    other = kind == "fan" and re.fullmatch(r"(.+) \[(.{1,8})\]", label)
                    if other:
                        label = other[1]
                    labels.append(label)
                    if labels.count(label) > 1:
                        label = f"{label} {labels.count(label)}"
                    key = f"{start}{kind}{number}"
                    if wanted is None or key in wanted:
                        value = None if asleep else _value(chip, kind, number, scale, *((0, 10_000_000) if other else (low, high)))
                        found.append({"name": key, "device": device, "label": label, "unit": other[2] if other else unit, "value": value})
        return found


def shown(row):
    """The value of a row of hardware(), as text."""
    if row["value"] is None:
        return "no reading"
    return f"{row['value']:.{1 if row['unit'] == '°C' else 0}f} {row['unit']}"


def hardware():
    """See Linux.hardware(). Windows has no documented way to ask, so there it gives nothing."""
    return [] if WINDOWS else Linux().hardware()


class Windows:
    """The same, from kernel32 and the performance counters (pdh.dll)."""
    COUNTERS = {"network": r"\Network Interface(*)\Bytes Total/sec", "gpu": r"\GPU Engine(*)\Utilization Percentage"}

    def __init__(self):
        self.before, self.queries = {}, {}

    def cpu(self):
        idle, kernel, user = (ctypes.c_uint64() for _ in range(3))
        if not ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, (idle, kernel, user))):
            return None
        before, self.before = self.before, (idle.value, kernel.value + user.value)  # the time of the kernel holds the idle time
        if not before or self.before[1] == before[1]:
            return None
        return 100 * (1 - (self.before[0] - before[0]) / (self.before[1] - before[1]))

    def memory(self):
        class Status(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32), *((name, ctypes.c_uint64) for name in (
                "total", "free", "page_total", "page_free", "virtual_total", "virtual_free", "extended"))]
        status = Status(ctypes.sizeof(Status))
        found = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return 100 * (1 - status.free / status.total) if found and status.total else None

    def _counter(self, name):
        """{instance: value} of a performance counter, or {} at first and where there is none."""
        pdh = ctypes.WinDLL("pdh")
        handle, pointer = ctypes.c_void_p, ctypes.POINTER
        if name not in self.queries:
            query, counter = handle(), handle()
            pdh.PdhOpenQueryW.argtypes = [ctypes.c_wchar_p, ctypes.c_size_t, pointer(handle)]
            pdh.PdhAddEnglishCounterW.argtypes = [handle, ctypes.c_wchar_p, ctypes.c_size_t, pointer(handle)]
            opened = not pdh.PdhOpenQueryW(None, 0, ctypes.byref(query)) and not pdh.PdhAddEnglishCounterW(query, self.COUNTERS[name], 0, ctypes.byref(counter))
            self.queries[name] = (query, counter) if opened else None
        if not self.queries[name]:
            return {}

        class Item(ctypes.Structure):  # PDH_FMT_COUNTERVALUE_ITEM_W with a double in it
            _fields_ = [("name", ctypes.c_wchar_p), ("status", ctypes.c_uint32), ("value", ctypes.c_double)]
        query, counter = self.queries[name]
        size, count = ctypes.c_uint32(), ctypes.c_uint32()
        pdh.PdhCollectQueryData.argtypes = [handle]
        pdh.PdhGetFormattedCounterArrayW.argtypes = [handle, ctypes.c_uint32, pointer(ctypes.c_uint32), pointer(ctypes.c_uint32), ctypes.c_void_p]
        pdh.PdhCollectQueryData(query)
        ask = lambda into: pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ctypes.byref(size), ctypes.byref(count), into)  # noqa: E731  0x200: PDH_FMT_DOUBLE
        ask(None)  # says how much room it needs
        if not size.value:
            return {}
        room = ctypes.create_string_buffer(size.value)
        if ask(room):
            return {}
        found = {}
        for item in ctypes.cast(room, pointer(Item))[:count.value]:
            if item.status in (0, 1):  # PDH_CSTATUS_VALID_DATA and _NEW_DATA
                found[item.name] = found.get(item.name, 0.) + item.value
        return found

    def network(self):
        found = self._counter("network")
        return sum(found.values()) * 8 / 1e6 if found else None

    def gpu(self):
        return busiest(self._counter("gpu"))

    battery = staticmethod(battery.level)
    fullscreen = fullscreen
    hour = staticmethod(hour)


def busiest(engines):
    """The load of a graphics card as the Task Manager has it: of its busiest engine, over all programs. `engines`: {"pid_1_luid_0x0_0x1_phys_0_eng_0_engtype_3D": percent}"""
    total = {}
    for name, value in engines.items():
        engine = name.partition("_luid_")[2]
        total[engine] = total.get(engine, 0.) + value
    return min(max(total.values()), 100.) if total else None


def reader():
    return Windows() if WINDOWS else Linux()


NAMES = "cpu", "memory", "cpu_temperature", "gpu", "gpu_temperature", "network", "battery", "hour", "fullscreen"


def read(source, names, about=None):
    """{name: number} of those that the system says now. `about` gets {name: (label, unit)} of those from hardware()."""
    found = {}
    if wanted := {name for name in names if signals.hardware(name)}:
        with suppress(OSError, ValueError, AttributeError):
            for row in source.hardware(wanted):
                if row["value"] is not None:
                    if about is not None:
                        about[row["name"]] = f"{row['device']}: {row['label']}", row["unit"]
                    found[row["name"]] = row["value"]
    for name in (name for name in names if name not in wanted):  # in their order: offered() makes the lists of the window from it
        with suppress(OSError, ValueError, AttributeError, RuntimeError):  # AttributeError: this system has no way to say it. RuntimeError: focus.py
            value = getattr(source, name)()
            if value is not None:
                found[name] = value
    return found


def offered():
    """The names of all that this computer can say. Takes a tenth of a second, as rates need two looks."""
    source = reader()
    read(source, NAMES)
    time.sleep(.1)
    return list(read(source, NAMES))


class Sensors:
    def __init__(self):
        self.values, self.names, self.thread, self.wake = {}, frozenset(), None, threading.Event()
        self.about = {}  # see read(). It only grows, so that who reads `values` finds them here

    def want(self, names):
        """Called by the thread that draws, with every picture."""
        names = frozenset(names)
        if names == self.names:
            return
        self.names = names
        self.wake.set()
        if names and not self.thread:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def _run(self):
        source = reader()
        while True:
            self.wake.clear()
            names = self.names
            if not names:
                self.values, source.before = {}, {}  # what was counted before a pause says nothing about now
                self.wake.wait()
                continue
            try:
                self.values = read(source, names, self.about)
            except Exception as error:  # a file that looks like none before must not end all others for good
                self.values = {}
                logging.warning("The computer could not be asked: %r", error)
            time.sleep(EVERY)
