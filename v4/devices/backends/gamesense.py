"""SteelSeries GG lighting for an MSI laptop's keyboard on Windows, such as that of the Titan GT77HX.

Not the rear lights (1038:1146): GG takes their colors and shows none, in every one of 21 ways to address them that were tried.
"""
import http.client
import json
import logging
import math
import threading
import time

from ...core.layout import KEYS, MAIN, USAGES, WIDTH
from ...core.scene import TITAN_KEYBOARD, TITAN_REAR, Device, Led
from ...core.vendor_profiles import is_titan
from ...system.steelseries_gg import GAME, address, revive, running
from ..base import Light, NotReady

REAR = "The rear light can't be controlled yet: SteelSeries GG accepts its colors but does not show them"
# Seconds after connecting at which the keys are bound once more. GG links them to the lights it knows at that moment: what is bound
# while GG still loads reaches none. Not for ever: at each binding GG writes its own profile to the keyboard for a moment.
REBINDS = 10, 40
LATE = 120, 300  # also then, if GG has only just come: it may load for minutes
SLEPT = 60  # seconds without a frame: the computer slept, and GG may have lost the keys meanwhile
_active = set()
_lock = threading.Lock()
_gg = {"at": None, "away": False, "since": -math.inf}  # where GG listened last, whether it was closed, and since when it is back


# Keys are addressed by their USB HID usage codes, which every keyboard shares, so GG puts each color on its key whatever the layout is.
# GG's "bitmap" mode instead samples a grid by the keys' places, and on a laptop's compact layout most keys then take a neighbor's color.
# A script handler sets all keys at once: as one handler per key GG writes them one by one, over a second for one picture.
def key_script(event, codes):
    keys = " ".join(map(str, codes))
    return (f"(handler \"{event}\" (lambda (data) (on-device \"rgb-per-key-zones\" show-on-keys: '({keys}) (colors: (frame: data)))))\n"
            f'(add-event-per-key-zone-use "{event}" "all")')


def key_colors(device, frame):
    """In the order of the script's keys. The column of a keyboard's light is its usage code."""
    return [list(frame[3 * led.column:3 * led.column + 3]) for led in device.leds]


def keyboard():
    """The keyboard as it is drawn. Only the Titan's keys are measured: another MSI laptop gets a usual US keyboard with a number pad."""
    if is_titan():
        return TITAN_KEYBOARD
    places = {(row, column): (x + size / 2 - MAIN, row + .5) for _, row, column, x, size, *_ in KEYS}
    unit, tall = 360 / (WIDTH - MAIN), 120 / 6
    leds = tuple(Led(0, usage, ((places[at][0] * unit, places[at][1] * tall),)) for usage, at in sorted(USAGES.items()) if at in places)
    return Device(TITAN_KEYBOARD.id, "MSI laptop keyboard", "keyboard", 360, 120, 1, 256, leds,
                  "Where the keys are: drawn as a US keyboard with a number pad", inside=True)


def _fresh(at, now):
    """Whether GG has only just come: it was closed, or listens elsewhere than before, as it does after each of its starts."""
    if _gg["away"] or _gg["at"] not in (None, at):
        _gg.update(away=False, since=now)
    _gg["at"] = at
    return now - _gg["since"] < 60


class GameSenseLight(Light):
    feed, fps = "maker", 15

    def __init__(self, device, switch, event):
        self.device, self.switch, self.event = device, switch, event
        self.connection = None
        self.sent, self.previous = 0., None
        self.drawn = 0.  # when a frame came last
        self.number = 0  # GG ignores an event whose value is that of the one before

    def post(self, endpoint, **data):
        try:
            self.connection.request("POST", "/" + endpoint, json.dumps(dict(data, game=GAME)),
                                    {"Content-Type": "application/json"})
            response = self.connection.getresponse()
            body = response.read()
        except (OSError, http.client.HTTPException):
            # A request without a complete response can't share its connection with the next one.
            self.connection.close()
            raise
        if response.status != 200:
            raise OSError(f"SteelSeries {endpoint}: HTTP {response.status} {body[:100]!r}")

    def open(self):
        at = address()
        self.connection = http.client.HTTPConnection(*at, timeout=30)
        self.post("game_metadata", game_display_name="V4 Lighting Studio", developer="Local", deinitialize_timer_length_ms=5000)
        self.bind()
        self.opened = self.drawn = time.monotonic()
        self.again = [*REBINDS, *(LATE if _fresh(at, self.opened) else ())]
        self.timeout(8)
        with _lock:
            _active.add(self.event)

    def bind(self):
        self.post("load_golisp_handlers", golisp=key_script(self.event, [led.column for led in self.device.leds]))

    def timeout(self, seconds):
        self.connection.timeout = seconds
        if self.connection.sock:
            self.connection.sock.settimeout(seconds)

    def draw(self, frame):
        if self.connection is None:
            self.open()
        now = time.monotonic()
        if now - self.drawn > SLEPT:  # bind at once and again, as after a start
            self.opened, self.again = now, [0, *REBINDS]
        self.drawn = now
        if self.again and now - self.opened >= self.again[0]:
            del self.again[0]
            self.bind()
            self.sent = 0.  # the lights may only now be linked: show them the picture, also a still one
        if frame == self.previous and now - self.sent < 2:
            return False
        self.number = self.number % 1000000 + 1
        self.post("game_event", event=self.event, data={"value": self.number, "frame": {"colors": key_colors(self.device, frame)}})
        if self.previous is None:
            logging.info("%s: SteelSeries GameSense accepted a frame", self.device.name)
        self.sent, self.previous = now, frame

    def same(self, options):
        return not options.get("native_profile") and options.get(self.switch, True) is True

    def release(self):
        if self.connection is None:
            return
        try:
            with _lock:
                bound = self.event in _active
                _active.discard(self.event)
                if bound and not _active:  # a script registers no event, so there is none to remove
                    self.timeout(3)
                    self.post("stop_game")
                    logging.info("GameSense released to the active SteelSeries GG profile")
        finally:
            self.connection.close()
            self.connection = None


def find(known, options):
    import hid

    why = options.get("why", {})

    def there_is(device, switch):
        return device.id not in known and options.get(switch, True) is True and bool(hid.enumerate(0x1038, int(device.id[-4:], 16)))

    keys, rear = there_is(TITAN_KEYBOARD, "keyboard"), there_is(TITAN_REAR, "rear")
    native = options.get("native_profile")
    if rear and not native:
        why[TITAN_REAR.id] = NotReady(REAR)
    if not keys and not native:
        return []
    there = running()
    if not there:
        _gg["away"] = True
    if keys:
        revive(there)
    if native:
        note = "Playing the active SteelSeries GG profile" if there else "SteelSeries GG is not running"
        why.update({device.id: NotReady(note) for device in (TITAN_KEYBOARD, TITAN_REAR)})
        return []
    if not there:
        why[TITAN_KEYBOARD.id] = NotReady("SteelSeries GG is not running")
        raise why[TITAN_KEYBOARD.id]
    return [GameSenseLight(keyboard(), "keyboard", "PERKEY")]
