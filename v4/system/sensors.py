"""What the computer says about itself, for core/signals.py: from the files of Linux in /proc and /sys, or documented calls of Windows. It only
reads. What a system does not offer is absent: on Windows no temperature is, and on Linux nothing about an NVIDIA card with NVIDIA's driver.

    sensors = Sensors()
    sensors.want({"cpu"})     from now on, on a thread of its own, twice a second; want(()) ends that
    sensors.values            {"cpu": 37.5}
"""
import ctypes
import logging
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path

from . import battery

PROC, SYS = Path("/proc"), Path("/sys")
EVERY = .5  # seconds between two readings
WINDOWS = sys.platform == "win32"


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


def busiest(engines):
    """The load of a graphics card as the Task Manager has it: of its busiest engine, over all programs. `engines`: {"pid_1_luid_0x0_0x1_phys_0_eng_0_engtype_3D": percent}"""
    total = {}
    for name, value in engines.items():
        engine = name.partition("_luid_")[2]
        total[engine] = total.get(engine, 0.) + value
    return min(max(total.values()), 100.) if total else None


def reader():
    return Windows() if WINDOWS else Linux()


NAMES = "cpu", "memory", "cpu_temperature", "gpu", "gpu_temperature", "network", "battery"


def read(source, names):
    """{name: number} of those that the system says now."""
    found = {}
    for name in names:
        with suppress(OSError, ValueError, AttributeError):  # AttributeError: this system has no way to say it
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
                self.values = read(source, names)
            except Exception as error:  # a file that looks like none before must not end all others for good
                self.values = {}
                logging.warning("The computer could not be asked: %r", error)
            time.sleep(EVERY)
