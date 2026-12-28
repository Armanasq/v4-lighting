"""The temperatures and the speeds of fans and pumps for the page Cooling, under the name `H`. It only reads, on a thread of its own, when asked to."""
import logging
import threading
import time
from contextlib import suppress

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..system import sensors

STALE = 3.  # seconds after which a value is too old to show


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
        said = {row["name"]: (f"{row['device']}: {row['label']}", row["unit"]) for row in rows}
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
        for row in self.rows.values():
            found.setdefault(row["device"], []).append({"label": row["label"], "value": sensors.shown(row), "known": row["value"] is not None})
        return [{"title": title, "rows": rows} for title, rows in found.items()]
