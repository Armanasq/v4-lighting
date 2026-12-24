"""How often the lights were changed that wear out with every change: in files, as the limit is for a day and not for one run of the app."""
import threading
import time

from ..core import secrets

DAY = 24 * 3600
MOST = 40  # changes a day
_lock = threading.Lock()


def changes(file, more=0, now=None):
    """When a light was changed in the last day, on time.time(), also by other processes. `more` changes are made now."""
    with _lock:
        now, known = now or time.time(), secrets.read(file).get("changes")
        found = [at for at in known if type(at) in (int, float) and now - DAY < at <= now] if isinstance(known, list) else []
        if more:
            secrets.write(file, {"changes": found + [now] * more})
        return found + [now] * more
