"""What two patterns remember, in one private file of this user (0600) that never leaves the computer and is in no exported profile: the last songs as eleven levels and colors each, and
one sealed letter. No titles, no times, no texts, nothing of the screen. Checked each time that it is read: what is damaged counts as not there.

{"songs": [{"loud": [0 to 100, ...], "notes": [0 to 359, ...], "clear": [0 to 100, ...]}],        COLUMNS of each, from the first moment to the last; the newest song comes last
 "letter": {"signal": one of SIGNALS, "salt": "16 hex digits", "opens": 20820, "won": 3, "lost": 1, "guess": "", "opened": false}}       opens: days since 1970

ponytail: the service and the window both write, and the one that comes last within the same few milliseconds wins. A lock if a score is ever lost by that.
"""
import hashlib
import math
import random
import re
import secrets as chance
import time

from . import secrets

FILE, COLUMNS, SONGS = "wonders.json", 11, 24
DAYS = 14                    # until a letter may be opened, if nobody says otherwise
SIGNALS = {                  # what the light can follow: all of it is what the hands do now, that anybody in the room can see or hear as well, and nothing of it says what is written
    "pace": "How fast you type", "even": "How evenly you type", "rest": "How long your hands have rested", "steady": "How long you have gone on without a pause",
    "quick": "How fast the pointer moves", "turn": "How much the way of the pointer turns"}
POINTER, RESTS = ("quick", "turn"), ("rest", "steady")


def _numbers(raw, most):
    return isinstance(raw, list) and len(raw) == COLUMNS and all(type(v) is int and 0 <= v <= most for v in raw)


def _song(raw):
    return isinstance(raw, dict) and raw.keys() == {"loud", "notes", "clear"} and _numbers(raw["loud"], 100) and _numbers(raw["notes"], 359) and _numbers(raw["clear"], 100)


def _letter(raw):
    return (isinstance(raw, dict) and raw.keys() == {"signal", "salt", "opens", "won", "lost", "guess", "opened"} and raw["signal"] in SIGNALS and isinstance(raw["salt"], str)
            and bool(re.fullmatch("[0-9a-f]{16}", raw["salt"])) and all(type(raw[k]) is int and 0 <= raw[k] < 10 ** 6 for k in ("opens", "won", "lost"))
            and (raw["guess"] == "" or raw["guess"] in SIGNALS) and type(raw["opened"]) is bool) if isinstance(raw, dict) and isinstance(raw.get("signal"), str) and isinstance(raw.get("guess"), str) else False


def read():
    """{"songs": [...], "letter": {...} or None}, only what is whole."""
    raw = secrets.read(FILE)
    songs = raw.get("songs") if isinstance(raw, dict) else None
    letter = raw.get("letter") if isinstance(raw, dict) else None
    return {"songs": [song for song in songs if _song(song)][-SONGS:] if isinstance(songs, list) else [], "letter": letter if _letter(letter) else None}


def _change(change):
    data = read()
    change(data)
    secrets.write(FILE, data)


def stamp():
    """Another one after each change of the file."""
    try:
        return (secrets.folder() / FILE).stat().st_mtime_ns
    except OSError:
        return 0


def keep(loud, notes, clear):
    """One more song: each from 0 to 1."""
    song = {"loud": [round(100 * float(v)) for v in loud], "notes": [round(360 * float(v)) % 360 for v in notes], "clear": [round(100 * float(v)) for v in clear]}
    _change(lambda data: data.update(songs=[*data["songs"], song][-SONGS:]))


def forget():
    """All songs."""
    _change(lambda data: data.update(songs=[]))


def today():
    return int((time.time() - time.timezone) // 86400)


def seal(pointer=True, idle=True, days=DAYS):
    """A new letter with one signal, drawn by chance, that nobody is told. Without the pointer where no app may see it, and without the rests where nobody tells."""
    signal = random.SystemRandom().choice([name for name in SIGNALS if (pointer or name not in POINTER) and (idle or name not in RESTS)])
    letter = {"signal": signal, "salt": chance.token_hex(8), "opens": today() + days, "won": 0, "lost": 0, "guess": "", "opened": False}
    _change(lambda data: data.update(letter=letter))
    return letter


def mark(**said):
    """Change what the letter says beside its signal: opens, won, lost, guess, opened."""
    def change(data):
        if data["letter"]:
            data["letter"].update(said)
    _change(change)


def tear():
    """No letter any more: the light then seals a new one."""
    _change(lambda data: data.update(letter=None))


def sign(letter):
    """What the page shows of the sealed letter to who asks, so that nobody can change what is in it unseen: SHA-256 of the salt and the signal's name, which are shown when it is opened."""
    found = hashlib.sha256((letter["salt"] + letter["signal"]).encode()).hexdigest()[:8].upper()
    return found[:4] + " " + found[4:]


def luck(won, lost):
    """How likely it is to win at least so often by chance alone, when both places are as likely."""
    count = won + lost
    return sum(math.comb(count, k) for k in range(won, count + 1)) / 2 ** count if count else 1.
