"""BanlanX SP630E, SP633E to SP635E, SP638E to SP63AE and their SP64xE twins over Bluetooth: controllers for strips, all in one color.

Source: github.com/monty68/uniled, commit 7b2536984403, MIT, custom_components/uniled/lib/ble/banlanx_6xx.py: L676-808 (models and what
they light), L833-866 (how they are recognized), L897-960 (the frame and the answer), L1142-1145, L1230-1234, L1267-1275 and L1344 (the
messages). They speak the same frame as the SP548E in banlanx.py, so message() there lets through what goes out.

Nobody says whether they store a color, and an SP548E stores each one that stays. So this light is never streamed, just as the mouse in
backends/msi_mouse.py: it gets one color of the look, and only after that has stood still for a minute, and five after the last change. At most 40 changes a day. Nobody here has seen one light up yet.
ponytail: a white light that its user lets shine together with the color stays as it is.
"""
import math
import time

from ...core import secrets
from . import banlanx, bluetooth, net, store
from .light import CHOSEN, LINEAR, OFF, NetworkLight

NAME, PORT, NEEDS = "BanlanX SP63xE and SP64xE", None, ()
HINT = "Connects over Bluetooth without pairing. The BanlanX app on a phone can't be connected at the same time."
WARNING = ("Shows one color, and changes it only after a look has stood still for one to five minutes: whether it stores every color in its "
           "memory, which wears out, is not known.")
SOURCE, SIZE = banlanx.SOURCE, banlanx.SIZE
# The first byte in its advertisement: its name, and the kinds of light it can be set up for that have colors.
MODELS = {0x1F: ("SP630E", (0x85, 0x86, 0x87, 0x88, 0x89, 0x8A, 0x8B, 0x8C, 0x8E)),
          **{code + twin: (f"SP6{3 + twin // 12}{name}E", kinds) for twin in (0, 12) for code, name, kinds in (
              (0x22, 3, (0x05,)), (0x23, 4, (0x07,)), (0x24, 5, (0x0A,)), (0x27, 8, (0x06,)), (0x28, 9, (0x08,)), (0x29, "A", (0x0B, 0x0E)))}}
PAUSE = .4       # seconds between two messages, as UniLED leaves them (UNILED_COMMAND_SETTLE_DELAY in lib/ble/device.py)
STILL, AGAIN, DAY, MOST = 60, 300, 86400, 40  # as in msi_mouse.py


def state(parts):
    """What the answer to QUERY says, at the places where UniLED reads it. ValueError if it is another one."""
    if len(parts) != 1 or len(parts[0]) < 53 or parts[0][:3] != bytes((0x53, banlanx.QUERY, 0)) or parts[0][5] != len(parts[0]) - 6:
        raise ValueError("The controller gave an unknown answer")
    data = parts[0]
    return {"firmware": net.text(data[11:18].decode("ascii", "replace"), 10), "kind": data[19], "power": int(data[29] > 0),
            "mode": data[32], "effect": data[33], "brightness": data[35], "color": list(data[37:40])}


class Controller(banlanx.Controller):
    read = staticmethod(state)
    last = 0.

    def send(self, *what, **how):
        time.sleep(max(0, self.last + PAUSE - time.monotonic()))
        super().send(*what, **how)
        self.last = time.monotonic()


def _mine(device):
    return device["maker"] == banlanx.MAKER and device["data"][1:2] == b"\x10" and device["data"][0] in MODELS


def _ident(device):
    return store.ident("sp6xx", device["address"])


def nearby(seconds):
    """See banlanx.nearby()."""
    return [{"address": _ident(d), "name": net.text(d["name"], default=NAME), "serial": d["address"]}
            for d in bluetooth.seen(seconds) if _mine(d)]


def lights(number, port=None):
    def wanted(devices):
        return [d for d in devices if _mine(d) and _ident(d) == number]
    found = wanted(bluetooth.seen(5, wanted))
    if not found:
        raise OSError("not in range")
    device = found[0]
    controller = Controller(device["address"])
    try:
        now = controller.state()
    finally:
        controller.close()
    model, kinds = MODELS[device["data"][0]]
    if now["kind"] not in kinds:
        raise ValueError(f"This {model} is set up for a strip without colors, or for one that is not known")
    name = net.text(device["name"], default=model)
    return [{"id": number, "family": "sp6xx", "address": device["address"], "port": 0, "name": name, "count": 1, "zone": 100, "length": 5000,
             "firmware": now["firmware"], "facts": [
                 ["Name", name], ["Model code", f"{device['data'][0]:02X}"], ["Model", model, "UniLED's list of model codes"],
                 ["Firmware", now["firmware"]], ["Number of LEDs", "not reported"]]}]


class Light(NetworkLight):
    fps, one_color, delay = 2, True, .05
    controller = wanted_color = None
    since, returns, ours = 0., False, False  # since when that color is wanted; after a test; whether it shows a color of the look

    def open(self):
        self.controller = Controller(self.entry["address"])
        self.now, self.ours = self.controller.state(), False
        self.measured(self.controller.took)
        return self.now

    def check(self):
        return self.controller.state()

    def away(self, state):
        return OFF if not state["power"] else CHOSEN if state["mode"] != banlanx.SOLID else ""

    def shows(self, state, frame):
        return {"power": 1, "mode": banlanx.SOLID, "brightness": 255, "color": list(frame.translate(LINEAR))}.items() <= state.items()

    def draw(self, frame):
        if frame != self.wanted_color:
            self.wanted_color, self.since = frame, time.monotonic()
        super().draw(frame)
        if self.online and frame == self.sent:
            self.state, self.returns = self.lit, False

    def test(self, seconds):
        """One color, as every one counts."""
        if super().test(seconds) is None:
            self.returns = True
            return None
        return bytes((0, 200, 0)) * (self.device.rows * self.device.columns)

    def _changes(self, more=0):
        """When it was changed in the last day, on time.time(), also by other processes. `more` changes are made now."""
        file, now = self.request.replace("test", "changes") + ".json", time.time()
        known = secrets.read(file).get("changes")
        found = [at for at in known if type(at) in (int, float) and now - DAY < at <= now] if isinstance(known, list) else []
        if more:
            secrets.write(file, {"changes": found + [now] * more})
        return found

    def ready(self, frame, now):
        if self.sent is None and self.shows(self.now, frame):
            self.state = self.lit  # it shows this already, from before a new start
            return False
        made = self._changes()
        if len(made) >= MOST:
            self.state = "Keeps its light today: its changes are used up"
            return False
        after, self.returns = self.returns, False
        if self.tested is not None:
            return True
        if after:
            return any(frame) or self.ours  # not for the dark frames of manage.test()
        wait = math.ceil(max(self.since + STILL - now, made[-1] + AGAIN - time.time() if made else 0))
        if wait > 0:
            self.state = f"Follows in {wait} s" if wait <= 90 else f"Follows in {wait / 60:.0f} minutes"
        return wait <= 0

    def show(self, frame):
        self.ours = self.ours or self.tested is None
        self._changes(1)  # before the messages: one that is lost may have changed it
        send = self.controller.send
        if self.sent is None:
            send(banlanx.POWER, 1)
            send(banlanx.MODE, banlanx.SOLID, 1)
        send(banlanx.COLOR, *frame.translate(LINEAR), 255)
        self.state = self.lit

    def restore(self, before):
        """`before` is from a file, and message() checks it like everything else."""
        now, send = self.controller.state(), self.controller.send
        kept = "power", "mode", "effect", "brightness", "color"
        if [now[key] for key in kept] == [before[key] for key in kept]:
            return  # nothing was changed
        self._changes(1)
        self.controller.known = before["mode"], before["effect"]
        if now["mode"] != banlanx.SOLID:
            send(banlanx.MODE, banlanx.SOLID, 1)  # it takes a color only in this mode
        send(banlanx.COLOR, *before["color"], before["brightness"])
        if before["mode"] != banlanx.SOLID:
            send(banlanx.MODE, before["mode"], before["effect"])
        if before["power"] != now["power"]:
            send(banlanx.POWER, before["power"])

    def shut(self):
        if self.controller:
            self.controller.close()
            self.controller = None
