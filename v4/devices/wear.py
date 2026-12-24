"""How often the lights were changed that wear out with every change: in files, as the limit is for a day and not for one run of the app."""
import threading
import time

from ..core import secrets

DAY = 24 * 3600
MOST = 40  # changes a day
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
