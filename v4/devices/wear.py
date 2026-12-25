"""How often the lights were changed that wear out with every change: in files, as the limit is for a day and not for one run of the app."""
import threading
import time
from contextlib import contextmanager, suppress
from pathlib import Path

from ..core import ipc, secrets

DAY = 24 * 3600
MOST = 40  # changes a day
_lock = threading.Lock()


def _boot():
    """(which start of the computer this is, seconds since then, also those asleep), or (None, 0.) where the system does not tell."""
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip(), time.clock_gettime(time.CLOCK_BOOTTIME)
    except (OSError, AttributeError):  # ponytail: Windows, where only the clock on the wall counts, so a clock set ahead ends the day early
        return None, 0.


def _passed(saved, now, boot, up):
    """Seconds since the file was written, as far as they surely passed. The clock on the wall does not say it: it jumps when it is set, and a
    computer whose clock has no power starts years ago. It counts only for the time that the computer was off."""
    wall = saved.get("wall")
    if type(wall) not in (int, float):
        return 0.  # an older file: its changes are on the clock of now
    if boot and saved.get("boot") == boot and type(saved.get("up")) in (int, float):
        return max(0., up - saved["up"])
    return max(0., now - wall, up)


@contextmanager
def _alone():
    """Nobody else counts meanwhile, no thread and no other process. A folder that can't be written has no lock, and takes no count either."""
    with _lock:
        lock = ipc.held("Changes", folder=secrets.folder())
        try:
            lock.__enter__()
        except TimeoutError:
            raise
        except OSError:
            lock = None
        try:
            yield
        finally:
            if lock:
                lock.__exit__(None, None, None)


def changes(file, more=0, now=None):
    """When a light was changed in the last day, on time.time(), also by other processes. `more` changes are made now. A file that can't be
    understood counts as a day that is used up, and a change from the future, before the clock was set right, as one made now.
    A change is forgotten only after a day has really passed, see _passed()."""
    with _alone():
        now, saved, (boot, up) = now or time.time(), secrets.read(file), _boot()
        known = saved.get("changes")
        if known is None and secrets.stamp(file) is None:
            known = []
        if not isinstance(known, list) or any(type(at) not in (int, float) for at in known):
            known, saved = [now] * MOST, {}
        there, passed = saved.get("wall") if type(saved.get("wall")) in (int, float) else now, _passed(saved, now, boot, up)
        ages = [age for at in known if (age := max(0., there - at) + passed) < DAY] + [0.] * more
        wall = max(there, now) if ages else now  # never back, or a clock that jumps to and fro would let time pass each time
        if more or known and (saved.get("boot") != boot or "wall" not in saved):  # the first look after a start: from now on the seconds count
            with suppress(() if more else OSError):
                secrets.write(file, {"changes": [wall - age for age in ages], "wall": wall, "boot": boot, "up": up})
        return [now - age for age in ages]
