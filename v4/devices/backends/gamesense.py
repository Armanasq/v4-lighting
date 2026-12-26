"""SteelSeries GG lighting for the Titan GT77HX on Windows."""
import http.client
import json
import logging
import threading
import time

from ...core.scene import TITAN_KEYBOARD, TITAN_REAR
from ...system.steelseries_gg import address, revive, running
from ..base import Light, NotReady

GAME = "V4LIGHTING-STUDIO"
ZONES = ("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
         "sixteen seventeen eighteen nineteen twenty twenty-one twenty-two twenty-three twenty-four "
         "twenty-five twenty-six twenty-seven twenty-eight twenty-nine thirty").split()
# Seconds after connecting at which the events are bound once more. GG links an event to the lights it knows at that moment: one bound
# while GG still loads reaches none. Not for ever: at each binding GG writes its own profile to the keyboard for a moment.
REBINDS = 10, 40
_active = set()
_lock = threading.Lock()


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


def rear_colors(frame):
    count = len(frame) // 3
    return {zone: dict(zip(("red", "green", "blue"), frame[3 * (i * count // len(ZONES)):][:3]))
            for i, zone in enumerate(ZONES)}


class GameSenseLight(Light):
    feed, fps = "maker", 15

    def __init__(self, device, switch, event):
        self.device, self.switch, self.event = device, switch, event
        self.connection = None
        self.sent, self.previous = 0., None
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
        self.connection = http.client.HTTPConnection(*address(), timeout=30)
        self.post("game_metadata", game_display_name="V4 Lighting Studio", developer="Local", deinitialize_timer_length_ms=5000)
        self.bind()
        self.opened, self.again = time.monotonic(), list(REBINDS)
        self.timeout(8)
        with _lock:
            _active.add(self.event)

    def bind(self):
        if self.switch == "keyboard":
            self.post("load_golisp_handlers", golisp=key_script(self.event, [led.column for led in self.device.leds]))
        else:
            self.post("bind_game_event", event=self.event, value_optional=True,
                      handlers=[{"device-type": "rgb-zoned-device", "zone": zone, "mode": "context-color", "context-frame-key": zone}
                                for zone in ZONES])

    def timeout(self, seconds):
        self.connection.timeout = seconds
        if self.connection.sock:
            self.connection.sock.settimeout(seconds)

    def draw(self, frame):
        if self.connection is None:
            self.open()
        now = time.monotonic()
        if self.again and now - self.opened >= self.again[0]:
            del self.again[0]
            self.bind()
            self.sent = 0.  # the lights may only now be linked: show them the picture, also a still one
        if frame == self.previous and now - self.sent < 2:
            return False
        pixels = {"colors": key_colors(self.device, frame)} if self.switch == "keyboard" else rear_colors(frame)
        self.number = self.number % 1000000 + 1
        self.post("game_event", event=self.event, data={"value": self.number, "frame": pixels})
        if self.previous is None:
            logging.info("%s: SteelSeries GameSense accepted a frame", self.device.name)
        self.sent, self.previous = now, frame

    def same(self, options):
        return not options.get("native_profile") and options.get(self.switch, True) is True

    def unbind(self):
        if self.switch != "keyboard":  # a script registers no event: GG answers 400 to removing one
            self.post("remove_game_event", event=self.event)

    def release(self):
        if self.connection is None:
            return
        try:
            with _lock:
                bound = self.event in _active
                _active.discard(self.event)
                if bound:
                    self.timeout(3)
                    if not _active:
                        try:
                            self.post("stop_game")
                            logging.info("GameSense released to the active SteelSeries GG profile")
                        finally:
                            self.unbind()
                    else:
                        self.unbind()
        finally:
            self.connection.close()
            self.connection = None


def find(known, options):
    import hid

    why = options.get("why", {})
    devices = ((TITAN_KEYBOARD, "keyboard", "PERKEY"), (TITAN_REAR, "rear", "REAR"))
    wanted = [(device, switch, event) for device, switch, event in devices
              if device.id not in known and options.get(switch, True) is True and hid.enumerate(0x1038, int(device.id[-4:], 16))]
    native = options.get("native_profile")
    if not wanted and not native:
        return []
    there = running()
    if wanted:
        revive(there)
    if native:
        note = "Playing the active SteelSeries GG profile" if there else "SteelSeries GG is not running"
        why.update({device.id: NotReady(note) for device, _, _ in devices})
        return []
    if not there:
        why.update({device.id: NotReady("SteelSeries GG is not running") for device, _, _ in wanted})
        raise why[wanted[0][0].id]
    return [GameSenseLight(device, switch, event) for device, switch, event in wanted]
