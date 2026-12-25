"""ELK-BLEDOM strips and lamps and their relatives over Bluetooth: the cheap ones of many names, for the apps duoCo Strip and Lotus Lantern.

Source: github.com/dave-code-ruiz/elkbledom, commit 1a8a89510f20, MIT, custom_components/elkbledom: models.json (the messages of each
model, its L2-565), model.py L149-222 (which model a name and a characteristic stand for), elkbledom.py L30-40 and L284-306 (sent without
a confirmation, and the pause). github.com/FergusInLondon/ELK-BLEDOM, commit 3f5248ee5521, has no license and says the same of the bytes.

Only "on" and the color are sent. No source says whether a color is stored, so one per second goes out at most. The light can't be asked
what it shows: the "query" of the source is its brightness message with a value of 250, and it never uses an answer.
Left out: MELK, which wants a greeting that also switches it off or sets its clock, DMRRBA, which speaks otherwise, and ELK-BTCW, XSL- and
LED LIGHT STRIP, which have no color there. LEDBLE is also the name of lights with the quite different Triones protocol. Those lack the
characteristic that this one writes to, so that is looked for after the user has added the light and before anything is sent.
For "LED-", JACKYLED and XROCKER that proves little: their ffe1 is common, and models.json knows no service or second characteristic of
theirs. Of the others it names a second one, but elkbledom.py L966-973 goes on without it, so its lack is no reason to refuse a light.
"""
import re
import time

from . import bluetooth, net, store
from .light import CLOSED, LINEAR, NetworkLight

NAME, PORT, NEEDS = "ELK-BLEDOM Bluetooth lights", None, ()
HINT = "Connects over Bluetooth without pairing. Its app on a phone can't be connected at the same time."
WARNING = ("Slow: one color per second. Some lamps store every color in their memory, so prefer calm pictures. It can't be asked what it "
           "shows, so it keeps our last color when the app ends, and stays white after a test. It is recognized by its name only, so add it "
           "only if you know it: another thing whose name begins with LED- would get the messages of a light. " + CLOSED)
SOURCE = "its Bluetooth name"
SIZE = "assumed, it does not report it, until you set it on the desk"
# (start of the name, handle of the characteristic if that tells two apart): (characteristic, message for on, message for a color).
MODELS = {
    ("ELK-BTC", None): ("fff3", "7e0004f00001ff00ef", "7e000503rrggbb0aef"),
    ("ELK-BLEDOB", None): ("fff3", "7e0704ff00010201ef", "7e070503rrggbb0aef"),
    ("ELK-BLEDDM", None): ("fff3", "7e0404f00001ff00ef", "7e000503rrggbb00ef"),
    ("ELK-BLEDOM0E", None): ("fff3", "7e0704ff00010201ef", "7e070503rrggbb0aef"),
    ("ELK-BLEDOM", 13): ("fff3", "7e0404f00001ff00ef", "7e070503rrggbb0aef"),
    ("ELK-BLEDOM", None): ("fff3", "7e0004f00001ff00ef", "7e000503rrggbb00ef"),
    ("ELK-BLE", None): ("fff3", "7e0004f00001ff00ef", "7e000503rrggbb00ef"),
    ("ELK-BULB2", None): ("fff3", "7e0004f00001ff00ef", "7e000503rrggbb00ef"),
    ("ELK-BULB", None): ("fff3", "7e00040100000000ef", "7e000503rrggbb00ef"),
    ("ELK-LAMPL", None): ("fff3", "7e00040100000000ef", "7e000503rrggbb00ef"),
    ("LEDBLE-", 14): ("ffe1", "7eff0401ffffffffef", "7eff0503rrggbbffef"),
    ("LEDBLE", None): ("ffe1", "7e00040100000000ef", "7e000503rrggbb00ef"),
    ("LED-", None): ("ffe1", "7e040401ffffff00ef", "7e070503rrbbgg00ef"),
    ("JACKYLED", None): ("ffe1", "7e040401ffffff00ef", "7e070503rrbbgg00ef"),
    ("XROCKER", None): ("ffe1", "7bff0401ffffffffbf", "7bff0503rrggbbffbf"),
}
COLORLESS = "ELK-BTCW",   # it begins like one that has colors
LAMPS = "ELK-BULB", "ELK-LAMPL"  # the others are strips
PAUSE = .3      # seconds after "on": an ELK-BLEDDM drops what comes sooner


def model(name, handle=None):
    """The key in MODELS for a name, the longest that fits, or None. `handle` is known only once it is connected."""
    fits = [key for key in MODELS if name.upper().startswith(key[0]) and key[1] in (None, handle)]
    return max(fits, key=lambda key: (key[1] is not None, len(key[0])), default=None) if not name.upper().startswith(COLORLESS) else None


def message(key, color=None):
    """The bytes for a color, or without one for on."""
    if color is None:
        return bytes.fromhex(MODELS[key][1])
    values = {channel: f"{value:02x}" for channel, value in zip(("rr", "gg", "bb"), bytes(color))}
    return bytes.fromhex(re.sub("rr|gg|bb", lambda channel: values[channel[0]], MODELS[key][2]))


def _found(devices):
    return {d["address"]: d for d in devices if model(d["name"])}.values()


def nearby(seconds):
    """See banlanx.nearby()."""
    return [{"address": store.ident("elk", d["address"]), "name": net.text(d["name"]), "serial": d["address"]}
            for d in _found(bluetooth.seen(seconds, silent=True))]


def connect(address, name):
    """(the connection, its model)"""
    try:
        link = bluetooth.Link(address, MODELS[model(name)][0], notes=False)
    except bluetooth.Foreign:
        raise net.Refused("This light has the name of an ELK-BLEDOM light but speaks another language, so nothing was sent to it") from None
    return link, model(name, link.handle)


def lights(number, port=None):
    def wanted(devices):
        return [d for d in _found(devices) if store.ident("elk", d["address"]) == number]
    found = wanted(bluetooth.seen(5, wanted, silent=True))
    if not found:
        raise OSError("not in range")
    address, name = found[0]["address"], net.text(found[0]["name"])
    link, key = connect(address, name)
    link.close()
    return [{"id": number, "family": "elk", "address": address, "port": 0, "name": name, "ref": name, "count": 1,
             **({"length": 60} if key[0].startswith(LAMPS) else {"length": 5000, "zone": 100}),
             "facts": [["Name", name], ["Speaks like", key[0], "elkbledom's list of models"], ["Number of LEDs", "not reported"]]}]


class Light(NetworkLight):
    curve = LINEAR
    rate, calm, delay = 1., 6, .05
    link = None

    def open(self):
        self.link, self.kind = connect(self.entry["address"], self.entry["ref"])
        self.on = False

    def check(self):
        self.link.check()

    def show(self, frame):
        if not self.on:
            self.link.send(message(self.kind), sure=False)
            self.on = True
            time.sleep(PAUSE)
        self.link.send(message(self.kind, frame.translate(LINEAR)), sure=False)

    def shut(self):
        if self.link:
            self.link.close()
            self.link = None
