"""How often the lights were changed that wear out with every change, or that lock up after many: in files, as the limit is for a day and not for
one run of the app.

Whether a light stores each color says "keeps" of its family (devices/products): true, false, or "unknown" where nobody has data. Then it is
treated as true until its user lets this one light show moving pictures: "lights": {"moving": {"on": [its id]}} in looks.json.
"still" of its family are the seconds that it rests from one change to the next, whatever it stores. Nobody can switch that off.
"""
import json
import math
import os
import sys
import threading
import time
from contextlib import contextmanager, suppress
from pathlib import Path

from ..core import secrets

DAY = 24 * 3600
MOST = 40  # changes a day
STILL = 5  # seconds that a color must stand still before it goes out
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
    from ..core import ipc  # only now, as in base.py: it takes its folder from the environment as it is at that moment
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


def _everyone(file):
    """On Windows, the folder where each user of this computer writes down their own changes of `file`, or None: a light that wears out does
    so for all of them. Each writes one file, which the others can read and can't change."""
    root = os.environ.get("V4_SHARED")
    if not root and sys.platform == "win32" and not os.environ.get("V4_INSTANCE") and os.environ.get("PROGRAMDATA"):  # a check counts by itself
        root = Path(os.environ["PROGRAMDATA"]) / "V4 Lighting"
    return Path(root) / "changes" / file if root else None


def _others(folder, mine, now, period):
    """When the other users changed it, as far as their files can be read."""
    found = []
    for path in folder.glob("*.json"):
        if path.name.lower() == mine.lower():
            continue
        with suppress(OSError, ValueError, TypeError, RecursionError):
            with open(path, "rb") as text:
                found += [at for at in json.loads(text.read(100_000)) if type(at) in (int, float) and -DAY < now - at < period]
    return found


def _tell(folder, mine, times):
    with suppress(OSError):  # without it each user counts alone
        folder.mkdir(parents=True, exist_ok=True)
        temp = folder / f"{mine}.tmp"
        temp.write_text(json.dumps(times), encoding="utf-8")
        temp.replace(folder / mine)


def changes(file, more=0, now=None, *, period=DAY):
    """When a light was changed in the requested period, on time.time(), also by other processes and users. `more` changes are made now. A file that can't be
    understood counts as a day that is used up, and a change from the future, before the clock was set right, as one made now.
    A change is forgotten only after a day has really passed, see _passed()."""
    with _alone():
        now, saved, (boot, up) = now or time.time(), secrets.read(file), _boot()
        known = saved.get("changes")
        if known is None and secrets.stamp(file) is None:
            known = []
        if not isinstance(known, list) or any(type(at) not in (int, float) for at in known):
            known, saved = [now] * (MOST if period == DAY else 1000), {}
        there, passed = saved.get("wall") if type(saved.get("wall")) in (int, float) else now, _passed(saved, now, boot, up)
        ages = [age for at in known if (age := max(0., there - at) + passed) < period] + [0.] * more
        wall = max(there, now) if ages else now  # never back, or a clock that jumps to and fro would let time pass each time
        if more or known and (saved.get("boot") != boot or "wall" not in saved):  # the first look after a start: from now on the seconds count
            with suppress(() if more else OSError):
                secrets.write(file, {"changes": [wall - age for age in ages], "wall": wall, "boot": boot, "up": up})
        times, shared = [now - age for age in ages], _everyone(file)
        if not shared:
            return times
        mine = f"{os.environ.get('USERNAME') or 'user'}.json"
        if more:
            _tell(shared, mine, times)
        return times + _others(shared, mine, now, period)


class Still:
    """Lets only a color out that has stood still, and so few a day that one is left for the hand-back."""
    def __init__(self, file, wait=None, pause=0, most=MOST):
        self.file, self.wait, self.pause = file, wait, pause  # seconds that it must stand still, and at least from one to the next
        self.most = most  # changes a day
        self.wanted, self.since, self.shown, self.sent = None, 0., None, False

    def wants(self, frame):
        if frame != self.wanted:
            self.wanted, self.since = frame, time.monotonic()

    def used(self):
        """What to tell the user when no more may go out today, or ""."""
        return "Keeps its light today: its changes are used up" if len(changes(self.file)) >= self.most - 1 else ""

    def waits(self):
        """What to tell him while the wanted one has to wait, or "" if it may go out."""
        wait = self.since + (STILL if self.wait is None else self.wait) - time.monotonic()
        if wait <= 0 or self.pause:
            if used := self.used():
                return used
            made = changes(self.file) if self.pause else ()
            wait = max(wait, max(made) + self.pause - time.time() if made else 0)
        return "" if wait <= 0 else f"Follows in {math.ceil(wait)} s" if wait <= 90 else f"Follows in {wait / 60:.0f} minutes"

    def goes(self):
        """Count one, before it is sent: one that fails may have changed the light."""
        changes(self.file, 1)
        self.shown, self.sent = None, True
