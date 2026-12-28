"""The interface for other programs on this computer: they set signals, say that something happened, color lights for a moment and choose a profile. docs/COMMAND_LINE.md has the
messages. It is there only while the user has it switched on: "programs" in "app" of looks.json.

One JSON object a line, and one line of answer. On Linux over a Unix socket in the runtime folder, which only its user may enter, with mode 0600.
On Windows over TCP on 127.0.0.1, whose first message has to be {"token": ...} from interface.json in the user's own folder, a new one with each
start. Python has no Unix sockets there. A named pipe that only one user may open would need its own code for access rights and waiting that runs
nowhere else, while this is the same code on both, so the checks on Linux try it too.

Whoever connects is not trusted to be sane. One thread serves all, never waits for one of them, and takes so little of each in a round
that the thread that draws, which shares Python's lock with it, does not notice. What is given here is replaced as a whole and never changed
in place, so the thread that draws just reads it.
"""
import collections
import contextlib
import json
import logging
import math
import re
import secrets as randomness
import selectors
import socket
import threading
import time

from ..core import ipc, secrets, signals
from ..core.layout import NAMES, USAGES
from ..core.store import Store

LINE = 32768     # bytes of one message: a color for each of a thousand lights and more
CLIENTS = 8      # with one more, the one that was silent for longest has to go
ROUND = .02      # seconds between two looks at what came
MESSAGES = 4     # of one client in a round, so 200 a second
SIGNALS = 64     # of all programs together
EVENTS = 32      # between two pictures. Older ones are forgotten
LONGEST = 3600   # seconds that a signal lasts at most, and USUAL if its program does not say
USUAL = 10
LEASE = 5        # the same for a color: a program that ended or hangs must not hold the lights
CHOICE = 1       # seconds between two choices of a profile, as each is a step to undo and written to the disk
COLOR = re.compile(r"#[0-9a-fA-F]{6}")


class Refused(ValueError):
    """What is wrong with a message, for its sender."""


def _number(message, key, usual=None, low=-1e12, high=1e12):
    value = message.get(key, usual)
    if type(value) not in (int, float) or not low <= value <= high:  # false for NaN too
        raise Refused(f'"{key}" has to be a number from {low:g} to {high:g}')
    return value


def _text(message, key, usual=None, most=40):
    value = message.get(key, usual)
    if not isinstance(value, str) or len(value) > most or not (value.isprintable() or not value):
        raise Refused(f'"{key}" has to be a text of at most {most} characters')
    return value


def _color(value):
    if not isinstance(value, str) or not COLOR.fullmatch(value):
        raise Refused('A color is written like "#FF8000"')
    return int(value[1:], 16)


def keys_of(device):
    """{name of a key: (row, column)} of the lights of a keyboard, where that is known."""
    there = {(led.row, led.column) for led in device.leds}
    if (device.rows, device.columns) == (1, 256):  # one column for each USB HID usage code
        at = {place: (0, usage) for usage, place in USAGES.items()}
        return {name: at[place] for name, place in NAMES.items() if at.get(place) in there}
    return dict(NAMES) if device.kind == "keyboard" and set(NAMES.values()) <= there else {}


class Client:
    def __init__(self, link, known):
        self.link, self.known = link, known  # known: it has said the token, or needs none
        self.waiting, self.since = b"", time.monotonic()
        self.heard = self.since


class Programs:
    """`look` gives what programs may see: (the devices as in scene.py, the ids of those that take no color from here, the data of looks.json, all readings).
    service/games.py serves games with the same thread, and says for itself what a message is."""
    TROUBLE = "Programs can't connect"

    def __init__(self, look):
        self.look, self.trouble = look, ""  # trouble: why there is no interface although it is switched on
        self.thread, self.over, self.token = None, None, ""
        self.given, self.colors = {}, {}  # {name: (reading, until)} and {device id: {(row, column): (color, until)}}
        self.made, self.chosen = (None, 0., {}), -math.inf
        self.happened = collections.deque(maxlen=EVENTS)  # the names of events, for the timelines of core/timelines.py

    # For the thread that draws

    def switch(self, on):
        if on == bool(self.over):
            return
        if on:
            self.over, before = threading.Event(), self.thread
            self.thread = threading.Thread(target=self._run, args=(self.over, before), daemon=True)
            self.thread.start()
        else:
            self.over.set()
            self.over, self.given, self.colors, self.trouble = None, {}, {}, ""
            self.happened.clear()

    def readings(self, now):
        return {name: reading for name, (reading, until) in self.given.items() if now < until}

    def events(self):
        """The names of what happened since the last call."""
        return [self.happened.popleft() for _ in range(len(self.happened))]

    def painted(self, now):
        """{device id: {(row, column): color}} of what programs color now. The same object as long as nothing changes."""
        colors, until, found = self.made
        if colors is not self.colors or now >= until:
            colors = self.colors
            found = {id: {cell: color for cell, (color, end) in cells.items() if now < end} for id, cells in colors.items()}
            found = {id: cells for id, cells in found.items() if cells}
            until = min((end for cells in colors.values() for _, end in cells.values() if now < end), default=math.inf)
            self.made = colors, until, found
        return found

    # Messages

    def answer(self, message):
        """What a message brings. Raises Refused with the reason."""
        now, what = time.monotonic(), message.get("do")
        work = {"signal": self._signal, "event": self._event, "color": self._color, "profile": self._profile, "list": self._list}.get(what if isinstance(what, str) else None)
        if not work:
            raise Refused('"do" has to be signal, event, color, profile or list')
        return {"ok": True, **(work(message, now) or {})}

    @staticmethod
    def _name(message):
        name = message.get("name")
        if not isinstance(name, str) or not signals.NAME.fullmatch(name):
            raise Refused('"name" has to be 1 to 40 of a-z, 0-9, _, - and .')
        return name

    def _event(self, message, now):
        self.happened.append(self._name(message))

    def _signal(self, message, now):
        name = self._name(message)
        if signals.computer(name):
            raise Refused(f"{name} is a signal of the computer itself")
        if name in signals.GAMES:
            raise Refused(f"{name} is a signal of a game")
        given = {key: one for key, one in self.given.items() if now < one[1]}
        if name not in given and len(given) >= SIGNALS:
            raise Refused(f"There are {SIGNALS} signals already")
        low, high = _number(message, "low", 0), _number(message, "high", 100)
        if low >= high:
            raise Refused('"low" has to be less than "high"')
        until = now + _number(message, "seconds", USUAL, .1, LONGEST)
        given[name] = {"value": _number(message, "value"), "low": low, "high": high,
                       "label": _text(message, "label", "") or name, "unit": _text(message, "unit", "", 8)}, until
        self.given = given

    def _color(self, message, now):
        devices, still, data, _ = self.look()
        device = next((device for device in devices if device.id == message.get("device")), None)
        if not device:
            raise Refused('"device" has to be the id of a device, as "list" gives it')
        if device.id in still:
            raise Refused(f"{device.id} gets few colors, as they may wear it out, so programs can't color it")
        cells = {}
        if "color" in message:
            cells.update(dict.fromkeys(((led.row, led.column) for led in device.leds), _color(message["color"])))
        for key, at in (("lights", {str(number): (led.row, led.column) for number, led in enumerate(device.leds)}), ("keys", keys_of(device))):
            wanted = message.get(key, {})
            if not isinstance(wanted, dict):
                raise Refused(f'"{key}" has to be an object of names and colors')
            for name, color in wanted.items():
                if name not in at:
                    raise Refused(f"{device.id} has none of {key} called {name[:20]!r}")
                cells[at[name]] = _color(color)
        if not cells:
            raise Refused('It needs "color" for all lights, "lights" or "keys"')
        until = now + _number(message, "seconds", LEASE, .1, LEASE)
        there = {one.id for one in devices}
        colors = {id: old for id, old in self.colors.items() if id in there}
        colors[device.id] = {**{cell: one for cell, one in colors.get(device.id, {}).items() if now < one[1]}, **{cell: (color, until) for cell, color in cells.items()}}
        self.colors = colors

    def _profile(self, message, now):
        name = _text(message, "name")
        if now - self.chosen < CHOICE:
            raise Refused(f"A profile can be chosen every {CHOICE} s")
        self.chosen = now
        try:
            return {"profile": Store().choose(name)}
        except (ValueError, OSError) as error:  # OSError: a full disk, or another process that holds the file
            raise Refused(str(error)) from None

    def _list(self, _, now):
        devices, still, data, readings = self.look()
        return {"devices": [{"id": device.id, "name": data["devices"].get(device.id, {}).get("name") or device.name, "kind": device.kind,
                             "lights": len(device.leds), "keys": list(keys_of(device)), "colorable": device.id not in still} for device in devices],
                "profiles": [look["name"] for look in data["looks"]], "signals": readings}

    # The thread that serves

    def _open(self):
        if not ipc.WINDOWS:
            path = ipc.private() / ipc.DOOR
            path.unlink(missing_ok=True)
            door = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            door.bind(str(path))
            path.chmod(0o600)  # nobody else came before: the folder lets only its user in
            door.listen(CLIENTS)
        else:
            door, self.token = socket.socket(), randomness.token_hex(32)
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                door.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            door.bind(("127.0.0.1", 0))
            door.listen(CLIENTS)  # before the file says where: whoever reads it may come at once
            secrets.write(ipc.KEY, {"version": 1, "port": door.getsockname()[1], "token": self.token})
        door.setblocking(False)
        return door

    def _run(self, over, before):
        if before:
            before.join()  # it takes its socket away last
        try:
            door = self._open()
        except OSError as error:
            self.trouble = f"{self.TROUBLE}: {error.strerror or error}"
            logging.warning("%s", self.trouble)
            return
        clients = {}
        with contextlib.closing(door), selectors.DefaultSelector() as ready:
            ready.register(door, selectors.EVENT_READ)
            while not over.is_set():
                # whoever has more to say than a round lets him is not asked for more: it stays in his own memory
                busy = any(self._whole(client) for client in clients.values())
                for key, _ in ready.select(0 if busy else .5):
                    if key.fileobj is door:
                        self._enter(door, clients, ready)
                    elif key.fileobj in clients and not self._whole(clients[key.fileobj]):  # one before it in this round may have taken its place
                        self._read(clients, ready, key.fileobj)
                for client in list(clients.values()):
                    self._serve(client, clients, ready)
                time.sleep(ROUND)
            for client in list(clients.values()):
                client.link.close()
        self._gone()

    def _gone(self):
        with contextlib.suppress(OSError):
            (secrets.folder() / ipc.KEY if ipc.WINDOWS else ipc.RUNTIME / ipc.DOOR).unlink()

    @staticmethod
    def _whole(client):
        """Whether a message of this client waits."""
        return b"\n" in client.waiting

    @staticmethod
    def _overflow(client):
        return len(client.waiting) > LINE and b"\n" not in client.waiting[:LINE]

    def _enter(self, door, clients, ready):
        with contextlib.suppress(OSError):
            link = door.accept()[0]
            link.setblocking(False)
            if len(clients) >= CLIENTS:
                self._leave(min(clients.values(), key=lambda client: client.heard), clients, ready)
            clients[link] = Client(link, not self.token)
            ready.register(link, selectors.EVENT_READ)

    @staticmethod
    def _leave(client, clients, ready):
        if clients.pop(client.link, None):
            ready.unregister(client.link)
            client.link.close()

    def _read(self, clients, ready, link):
        client = clients[link]
        try:
            more = link.recv(LINE)
        except BlockingIOError:
            return
        except OSError:
            more = b""
        client.waiting += more
        client.heard = time.monotonic()
        if not more or self._overflow(client):
            self._leave(client, clients, ready)

    def _serve(self, client, clients, ready):
        for _ in range(MESSAGES):
            line, end, rest = client.waiting.partition(b"\n")
            if not end or client.link not in clients:
                return
            client.waiting = rest
            try:
                message = json.loads(line)
                if not isinstance(message, dict):
                    raise Refused("A message is one JSON object on one line")
                if not client.known:
                    if not isinstance(message.get("token"), str) or not randomness.compare_digest(message["token"].encode(errors="replace"), self.token.encode()):
                        return self._leave(client, clients, ready)  # not even a reason, and no second try
                    client.known, said = True, {"ok": True}
                else:
                    said = self.answer(message)
            except Refused as error:
                said = {"ok": False, "why": str(error)}
            except (ValueError, RecursionError):
                if not client.known:
                    return self._leave(client, clients, ready)
                said = {"ok": False, "why": "A message is one JSON object on one line"}
            except Exception as error:  # a fault of ours costs this client its connection, and nobody else anything
                logging.warning("A message of a program failed: %r", error)
                return self._leave(client, clients, ready)
            try:
                text = json.dumps(said).encode() + b"\n"
                if client.link.send(text) != len(text):
                    raise BlockingIOError
            except OSError:  # it does not read what it asked for
                return self._leave(client, clients, ready)
