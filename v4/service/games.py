"""What games send through Valve's Game State Integration, as signals: see core/signals.py, and system/gamefiles.py for the file that asks a game
to send it. It is there only while the user has it switched on: "games" in "app" of looks.json.

HTTP on 127.0.0.1 alone. A message counts only with the token that the file carries. Whoever sends is not trusted to be sane: as in programs.py one
thread serves all and waits for nobody. A request has a size limit and has to be there whole within PATIENCE, only a few can wait at once, one is
looked at in a round, and each connection gets one answer. Anything else is hung up on without a word.

The names of the fields are what two independent sources agree on: antonpup's CounterStrike2GSI (GPL-3.0) and Dota2GSI, rakijah/CSGSI (MIT),
and recorded messages of lexogrine/csgogsi (MIT), k0valik/Gegenschlag (MIT) and MrBean355/dota2-gsi (Apache-2.0).
"""
import contextlib
import json
import logging
import re
import secrets as randomness
import socket
import time

from ..core import ipc, signals
from ..system import gamefiles
from .programs import Programs

LARGEST = 65536  # bytes of the body of a message. Those of these parts of a game are a few thousand
HEADER = 4096
PATIENCE = 2     # seconds from connecting to the whole message
PACE = .02       # seconds at least between two messages that are looked at, so 50 a second. A game sends 10 at most
AWAY = 15        # seconds without a message until what a game said is forgotten. It sends one every 5 s, see gamefiles.text()
ANSWER = b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
PHASES = {"freezetime": 1, "live": 2, "over": 3}
KEEP = object()  # a value that this message says nothing about: the last one stays


def _number(found, key, most=100):
    value = found.get(key) if isinstance(found, dict) else None
    return value if type(value) in (int, float) and 0 <= value <= most else None  # false for NaN too


def _part(found, key):
    value = found.get(key)
    return value if isinstance(value, dict) else {}


def _cs2(message, provider):
    found = {}
    if played := _part(message, "round"):
        found["cs2_bomb"] = int(played.get("bomb") == "planted")
        found["cs2_round"] = PHASES.get(str(played.get("phase")))
    player = _part(message, "player")
    # While the player is dead the game tells of whoever he watches: that is not his health
    if not player.get("steamid") or player.get("steamid") != provider.get("steamid"):
        return found
    state = _part(player, "state")
    if state:
        flash = _number(state, "flashed", 255)
        found.update(cs2_health=_number(state, "health"), cs2_armor=_number(state, "armor"), cs2_flash=None if flash is None else flash * 100 / 255,
                     cs2_ammo=None if "weapons" in player else KEEP)
        for weapon in _part(player, "weapons").values():
            if isinstance(weapon, dict) and weapon.get("state") in ("active", "reloading"):
                clip, full = _number(weapon, "ammo_clip", 1000), _number(weapon, "ammo_clip_max", 1000)
                if clip is not None and full and clip <= full:  # a knife and a grenade have none
                    found["cs2_ammo"] = 100 * clip / full
    return found


def _dota(message, _):
    hero = _part(message, "hero")  # while watching a game it has a part for each player instead, and none of these
    alive = hero.get("alive")
    return {"dota_health": _number(hero, "health_percent"), "dota_mana": _number(hero, "mana_percent"), "dota_alive": int(alive) if type(alive) is bool else None}


def told(message):
    """(the first letters of the names of its game's signals, {name: value}) of a message, or None if it is of no game that is known."""
    provider = _part(message, "provider")
    known = {730: ("cs2_", _cs2), 570: ("dota_", _dota)}.get(provider.get("appid")) if type(provider.get("appid")) is int else None
    if not known:
        return None
    return known[0], {name: value for name, value in known[1](message, provider).items() if value is not None}


def request(data):
    """The body of a request, None if not all of it is there yet, False if it is none that counts."""
    head, end, body = data.partition(b"\r\n\r\n")
    if not end:
        return None if len(data) <= HEADER else False
    first, *lines = head.split(b"\r\n")
    fields = [line.partition(b":")[::2] for line in lines]
    lengths = [value.strip() for name, value in fields if name.strip().lower() == b"content-length"]
    if (len(head) > HEADER or not re.fullmatch(rb"POST \S+ HTTP/1\.[01]", first) or len(lengths) != 1 or not re.fullmatch(rb"\d{1,7}", lengths[0])
            or int(lengths[0]) > LARGEST or any(name.strip().lower() == b"transfer-encoding" for name, _ in fields)):
        return False
    length = int(lengths[0])
    return body[:length] if len(body) >= length else None


class Games(Programs):
    TROUBLE = "Games can't connect"

    def __init__(self):
        super().__init__(None)
        self.port, self.next = 0, 0.

    def _open(self):
        self.port, self.token = gamefiles.access()
        door = socket.socket()
        try:
            if ipc.WINDOWS:
                door.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:  # else it can't be switched on again for a minute. Another program that listens there still keeps it out
                door.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            door.bind(("127.0.0.1", self.port))
            door.listen(8)
            door.setblocking(False)
        except OSError:
            door.close()
            raise
        return door

    def _gone(self):
        pass

    @staticmethod
    def _whole(client):
        return request(client.waiting) is not None

    @staticmethod
    def _overflow(client):
        return request(client.waiting) is False

    def _serve(self, client, clients, ready):
        now = time.monotonic()
        if client.link not in clients:
            return
        body = request(client.waiting)
        if body is None:
            if now - client.since > PATIENCE:
                self._leave(client, clients, ready)
            return
        if now < self.next:
            return
        self.next = now + PACE
        try:
            # who does not know the token gets nothing parsed: the game sends it as it is, somewhere in its message
            message = json.loads(body) if self.token.encode() in body else None
            token = _part(message, "auth").get("token") if isinstance(message, dict) else None
            if isinstance(token, str) and randomness.compare_digest(token.encode(errors="replace"), self.token.encode()):
                self._take(message, now)
                client.link.send(ANSWER)
        except (ValueError, RecursionError, OSError):
            pass
        except Exception as error:  # a fault of ours costs this message, and nobody else anything
            logging.warning("A message of a game failed: %r", type(error).__name__)
        self._leave(client, clients, ready)

    def _take(self, message, now):
        if not (found := told(message)):
            return
        game, values = found
        old = {name: one for name, one in self.given.items() if now < one[1]}
        given = {name: one for name, one in old.items() if not name.startswith(game)}
        for name, value in values.items():
            if value is KEEP:
                if name in old:
                    given[name] = old[name][0], now + AWAY
            else:
                given[name] = signals.reading(name, value), now + AWAY
        self.given = given
