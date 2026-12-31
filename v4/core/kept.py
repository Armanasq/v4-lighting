"""What two patterns remember of the days at this desk, only if the user chose that ("remember" of "app" in looks.json) and only on this computer: nothing of it is sent
anywhere, is in an exported file, or says what was written, read or heard.

    kept.on                    whether it is chosen. The service says so (service/diary.py), so what the window draws in small neither reads nor writes any of this
    being(), keep_being(life)  what stays with the small being of light, see engine/being.py: {"born", "calm", "frights", "color", "likes", "second"}
    add(when, colors, ...)     one row for this minute of the day
    days()                     {day: its rows}, the newest last
    forget()                   deletes all of it

A day is a file of its own with a row of 43 bytes for each minute: the minute, what happened in it, how many keys were pressed, and thirteen colors, of the lower and of the upper
half of the screen from left to right. Nobody can read a text or know a face in thirteen colors. A day begins at five in the morning, so that a late evening belongs to
the day before. The oldest are deleted: DAYS files of at most 62 kB are less than 1 MB.

What is read is checked. A file that is not as it should be counts as not there, and the next write begins anew.
"""
import math
import os
import time
from contextlib import suppress

import numpy as np

from . import secrets

on = False
BEING, PLACES = "being.json", 24
DAYS, BEGINS = 14, 5         # how many days are kept, and the hour at which one begins
LOWER, UPPER = 7, 6          # colors of the lower and the upper half
ROW = np.dtype([("minute", "<u2"), ("marks", "u1"), ("typed", "u1"), ("colors", "u1", (LOWER + UPPER, 3))])
HEAD = b"V4 day 1"
MUSIC, DARK, LIGHTS = 1, 2, 4  # marks: music played, the lights were off, the colors are those of the lights as the screen could not be seen


def today(when=None):
    """The number of the day, from 1970, by the clock on the wall."""
    return _clock(when) // 1440


def minute(when=None):
    return _clock(when) % 1440


def _clock(when):
    at = time.localtime(when)
    return (int(time.mktime(at)) + at.tm_gmtoff) // 60 - BEGINS * 60


def stamp(name):
    return secrets.stamp(name)


# The being

def being():
    raw = secrets.read(BEING)
    number = lambda value, most: float(value) if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= most else 0.  # noqa: E731
    color, likes, now = raw.get("color"), raw.get("likes"), today()
    born = int(number(raw.get("born"), now)) or now
    return {"born": born, "calm": number(raw.get("calm"), 1e8), "frights": int(number(raw.get("frights"), 1e8)), "second": int(number(raw.get("second"), now)),
            "color": color if isinstance(color, list) and len(color) == 3 and all(type(v) in (int, float) and 0 <= v <= 1 for v in color) and max(color) > .05 else None,
            "likes": {tuple(one[:3]): float(one[3]) for one in likes[:PLACES] if isinstance(one, list) and len(one) == 4 and all(type(v) is int and abs(v) < 1000 for v in one[:3])
                      and number(one[3], 1e8)} if isinstance(likes, list) else {}}


def keep_being(life):
    best = sorted(life["likes"].items(), key=lambda one: -one[1])[:PLACES]
    secrets.write(BEING, {**life, "color": life["color"] and [round(v, 4) for v in life["color"]], "calm": round(life["calm"], 1), "likes": [[*place, round(much, 1)] for place, much in best]})


# The days

def _folder():
    return secrets.folder() / "days"


def _files():
    """{day: its file}, the oldest first."""
    with suppress(OSError):
        return dict(sorted((int(path.stem), path) for path in _folder().iterdir() if path.suffix == ".day" and path.stem.isascii() and path.stem.isdigit()))
    return {}


def _read(path):
    """The rows of a file, or None if it is damaged. What a power cut left of a last row is no damage."""
    try:
        if path.stat().st_size > len(HEAD) + 1440 * ROW.itemsize:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if data[:len(HEAD)] != HEAD:
        return None
    rows = np.frombuffer(data, ROW, (len(data) - len(HEAD)) // ROW.itemsize, len(HEAD))
    good = len(rows) == 0 or rows["minute"].max() < 1440 and (np.diff(rows["minute"].astype(int)) > 0).all() and rows["marks"].max() < 8
    return rows if good else None


def add(when, colors, marks=0, typed=0):
    """colors: LOWER + UPPER rows of red, green and blue, 0 to 255."""
    day, folder = today(when), _folder()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / f"{day}.day"
    row = np.zeros(1, ROW)
    row["minute"], row["marks"], row["typed"], row["colors"] = minute(when), marks, min(typed, 255), np.asarray(colors, np.uint8)
    old = _read(path)
    if old is None or len(old) == 0:
        path.unlink(missing_ok=True)
        for number, one in list(_files().items()):
            if not day - DAYS < number <= day:  # too old, or from a clock that went wrong
                one.unlink(missing_ok=True)
    elif old["minute"][-1] >= row["minute"][0]:  # the clock went back, as at the end of summer time
        return
    with open(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600), "r+b") as file:
        file.seek(0, os.SEEK_END)
        if file.tell() == 0:
            file.write(HEAD)
        file.seek(len(HEAD) + (0 if old is None else len(old)) * ROW.itemsize)  # over what a power cut left
        file.write(row.tobytes())
        file.truncate()


def days():
    now = today()
    return {day: rows for day, path in _files().items() if now - DAYS < day <= now and (rows := _read(path)) is not None and len(rows)}


def any_kept():
    return bool(_files()) or secrets.stamp(BEING) is not None


def forget():
    """All of it, also what was moved aside because it was damaged."""
    for path in [*_folder().glob("*"), *secrets.folder().glob(BEING + "*")]:
        path.unlink(missing_ok=True)
    with suppress(OSError):
        _folder().rmdir()
