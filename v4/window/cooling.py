"""The temperatures and the speeds of fans and pumps for the page Cooling, under the name `H`. It only reads, on a thread of its own, when asked to."""
import logging
import re
import threading
import time
from contextlib import suppress

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..system import sensors

STALE = 3.  # seconds after which a value is too old to show
# What the names of the chips stand for, those first that most look for. The name itself stays beside it, as other programs show that
PLAIN = (("Processor", "coretemp|k10temp|zenpower|cpu_thermal"), ("Graphics card", "amdgpu|radeon|nouveau|nvidia|i915|xe"), ("SSD", "nvme"), ("Drive", "drivetemp"), ("Memory", "spd5118|jc42"),
         ("Wi-Fi", "iwlwifi.*|ath1.*|mt7.*"), ("Mainboard", "acpitz|nct6.*|it87.*|asus.*|gigabyte_wmi|pch_.*"))
LABELS = (r"Package id 0$", "Whole processor"), (r"Package id (\d+)$", r"Whole processor \1"), (r"Composite$", "Whole drive"), (r"(fan|temperature) (\d+)$", lambda m: f"{m[1].capitalize()} {m[2]}")


def plain(row):
    """(rank, title, label) of a row of sensors.hardware() in words that say what is measured."""
    name, _, number = row["device"].rpartition(" ") if re.search(r" \d+$", row["device"]) else (row["device"], "", "")
    rank = next((n for n, (_, chips) in enumerate(PLAIN) if re.fullmatch(chips, name)), len(PLAIN))
    title = f"{PLAIN[rank][0]}{' ' * bool(number)}{number} ({name})" if rank < len(PLAIN) else row["device"]
    return rank, title, next((re.sub(old, new, row["label"]) for old, new in LABELS if re.match(old, row["label"])), row["label"])


class Cooling(QObject):
    changed = Signal()
    found = Signal(object)  # the rows of one reading, from the thread that did it

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.rows, self.stamp, self.thread = bridge, {}, 0., None
        self.found.connect(self._take)
        self.look()

    @Slot()
    def look(self):
        """Read anew. What a sensor said a while ago is not shown meanwhile."""
        if time.monotonic() - self.stamp > STALE and any(row["value"] is not None for row in self.rows.values()):
            self.rows = {name: {**row, "value": None} for name, row in self.rows.items()}
            self.changed.emit()
        if not (self.thread and self.thread.is_alive()):  # one that hangs in a driver is not joined by another
            self.thread = threading.Thread(target=self._ask, daemon=True)
            self.thread.start()

    def _ask(self):
        try:
            rows = sensors.hardware()
        except Exception as error:
            logging.warning("The temperatures and speeds could not be read: %r", error)
            rows = []
        with suppress(RuntimeError):  # the window is closed
            self.found.emit(rows)

    def _take(self, rows):
        self.stamp = time.monotonic()
        # One that was here and is gone keeps its place, without a value
        self.rows = {**{name: {**row, "value": None} for name, row in self.rows.items()}, **{row["name"]: row for row in rows}}
        said = {row["name"]: ("{1}: {2}".format(*plain(row)), row["unit"]) for row in rows}
        if not said.items() <= self.bridge.hardware.items():  # for the lists of what an effect can follow
            taken = {label for label, _ in said.values()}  # two of one label in a list would be one: what is gone gives way
            self.bridge.hardware = {**{name: one for name, one in self.bridge.hardware.items() if one[0] not in taken}, **said}
            self.bridge.changed.emit()
        self.changed.emit()

    able = Property(bool, lambda self: not sensors.WINDOWS, notify=changed)
    read = Property(bool, lambda self: self.stamp > 0, notify=changed)

    @Property("QVariantList", notify=changed)
    def devices(self):
        """[{"title", "rows": [{"label", "value": as text, "known"}]}]"""
        found = {}
        for row in sorted(self.rows.values(), key=lambda row: plain(row)[0]):
            _, title, label = plain(row)
            found.setdefault(title, []).append({"label": label, "value": sensors.shown(row), "known": row["value"] is not None})
        return [{"title": title, "rows": rows} for title, rows in found.items()]
