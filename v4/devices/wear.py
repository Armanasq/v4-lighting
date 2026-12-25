"""How often the lights were changed that wear out with every change: in files, as the limit is for a day and not for one run of the app.

Whether a light stores each color says "keeps" of its family (devices/products): true, false, or "unknown" where nobody has data. Then it is
treated as true until its user lets this one light show moving pictures: "lights": {"moving": {"on": [its id]}} in looks.json.
"""
import math
import threading
import time

from ..core import secrets

DAY = 24 * 3600
MOST = 40  # changes a day
STILL = 5  # seconds that a color must stand still before it goes out
_lock = threading.Lock()


def changes(file, more=0, now=None):
    """When a light was changed in the last day, on time.time(), also by other processes. `more` changes are made now. A file that can't be
    understood counts as a day that is used up, and a change from the future, before the clock was set right, as one made now."""
    with _lock:
        now, known = now or time.time(), secrets.read(file).get("changes")
        if known is None and secrets.stamp(file) is None:
            known = []
        if not isinstance(known, list) or any(type(at) not in (int, float) for at in known):
            known = [now + 1] * MOST
        found = [min(at, now) for at in known if at > now - DAY]
        if more or any(at > now for at in known):
            secrets.write(file, {"changes": found + [now] * more})
        return found + [now] * more


class Still:
    """Lets only a color out that has stood still, and so few a day that one is left for the hand-back."""
    def __init__(self, file, wait=None, pause=0):
        self.file, self.wait, self.pause = file, wait, pause  # seconds that it must stand still, and at least from one to the next
        self.wanted, self.since, self.shown, self.sent = None, 0., None, False

    def wants(self, frame):
        if frame != self.wanted:
            self.wanted, self.since = frame, time.monotonic()

    def used(self):
        """What to tell the user when no more may go out today, or ""."""
        return "Keeps its light today: its changes are used up" if len(changes(self.file)) >= MOST - 1 else ""

    def waits(self):
        """What to tell him while the wanted one has to wait, or "" if it may go out."""
        wait = self.since + (STILL if self.wait is None else self.wait) - time.monotonic()
        if wait <= 0 or self.pause:
            if used := self.used():
                return used
            made = changes(self.file) if self.pause else ()
            wait = max(wait, made[-1] + self.pause - time.time() if made else 0)
        return "" if wait <= 0 else f"Follows in {math.ceil(wait)} s" if wait <= 90 else f"Follows in {wait / 60:.0f} minutes"

    def goes(self):
        """Count one, before it is sent: one that fails may have changed the light."""
        changes(self.file, 1)
        self.shown, self.sent = None, True
