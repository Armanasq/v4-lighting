"""Home Assistant as a bridge to every light that it knows: Tuya, Zigbee, Z-Wave, Matter, Shelly, ESPHome, Tasmota, Kasa and more.

Source: developers.home-assistant.io, "WebSocket API" and "Light entity". The user makes a "long-lived access token".
It opens all of Home Assistant, so it is kept like a password and sent only to the address it was entered for.
Home Assistant answers a call only when the light has done it, so this does not wait, and a light has at most one
call open. No limit is published. Behind it can be a slow radio network, or lamps that store each color, so it
gets few calls with soft transitions.

It tells every change of our lights ("subscribe_entities"), so a light that is switched off elsewhere is known before the next color. Its
"context" does not say who did it: for 5 s after a call Home Assistant writes the context of that call to what the light itself reports, also
if someone pressed its switch. So this goes by what was called: a light that was seen on does not go off because of light.turn_on.
"""
import colorsys
import json
import re
import ssl
import time

from . import net, store
from ..base import PROGRAM
from .light import CHOSEN, OFF, NetworkLight
from .websocket import WebSocket

NAME, SERVICE, PORT, NEEDS = "Home Assistant", "_home-assistant._tcp.local", 8123, ("address", "token")
HINT = "In Home Assistant open your profile, Security, Long-lived access tokens. Create one and paste it here."
WARNING = ("Slow: one color per second, faded. Some lamps store every color in their memory, so prefer calm pictures. "
           "Without https the token crosses your network unencrypted.")
SOURCE = "Home Assistant"
TOTAL = 10.     # calls/s to all lights of one Home Assistant
FRESH = 15      # seconds for which the states of all lights are good enough; the changes of ours come by themselves
DIM = 8         # of 255: some lamps call less than this off
_TOKEN, _ENTITY = re.compile(r"[\x21-\x7e]{20,1000}"), re.compile(r"light\.[a-z0-9_]{1,90}")
_MODES = {"hs": 2, "xy": 2, "rgb": 3, "rgbw": 4, "rgbww": 5}  # with a color, and its numbers
_FADES = 32     # of supported_features


def found(service):
    """Without a serial, so that no stranger who uses its name gets the token sent to another address."""
    return {"name": net.text(service["text"].get("location_name"), default="Home Assistant"), "serial": ""}


def pair(address, port, token=""):
    """(door, key). Uses TLS if it is there, and then only with this certificate for ever."""
    if not isinstance(token, str) or not _TOKEN.fullmatch(token):
        raise net.Refused(HINT)
    door = f"homeassistant:{address}:{port}"
    try:
        key = {"token": token, "tls": True}
        home = Home(door, address, port, key)
    except ssl.SSLError:
        key = {"token": token, "tls": False}
        home = Home(door, address, port, key)
    if key["tls"]:
        key["pin"] = home.socket.seen
    home.close()
    return door, key


class Home(net.Shared):
    """The one connection to a Home Assistant, for all its lights."""
    def __init__(self, door, address, port, key):
        super().__init__()
        if not key.get("token"):
            raise net.Refused("The access token is missing. Add it again")
        self.number, self.open, self.failed, self.known, self.asked = 0, {}, {}, {}, float("-inf")
        self.last, self.shone, self.quit = {}, set(), {}  # whether we last called it to be on; seen on after that; switched off elsewhere, see _changed()
        self.socket = WebSocket(address, port, "/api/websocket", key.get("tls") is True, key.get("pin"))
        try:
            if self._next(3).get("type") != "auth_required":
                raise ValueError("This is not Home Assistant")
            self.socket.send(json.dumps({"type": "auth", "access_token": key["token"]}))
            answer = self._next(5)
            if answer.get("type") != "auth_ok":
                raise net.Refused("Home Assistant does not accept this token")
            self.version = net.text(answer.get("ha_version"), 40)
        except BaseException:
            self.close()
            raise

    def _next(self, timeout):
        text = self.socket.receive(timeout)
        if text is None:
            raise TimeoutError("Home Assistant does not answer")
        message = net.parse(text)
        return message if isinstance(message, dict) else {}

    def _ask(self, kind, light=None, **values):
        self.number += 1
        self.open[self.number] = light, time.monotonic()
        self.socket.send(json.dumps({"id": self.number, "type": kind, **values}))
        return self.number

    def _collect(self, number=None, timeout=0.):
        """Take in what has arrived. With a `number` wait for that answer and return it."""
        end = time.monotonic() + timeout
        while True:
            text = self.socket.receive(max(0, end - time.monotonic()))
            if text is None:
                if number is None:
                    return None
                raise TimeoutError("Home Assistant does not answer")
            message = net.parse(text)
            if isinstance(message, dict) and message.get("type") == "event":
                self._changed(net.part(message, "event"))
            light, _ = self.open.pop(message.get("id"), (None, 0)) if isinstance(message, dict) else (None, 0)
            if light and message.get("success") is not True:
                self.failed[light] = net.text(net.part(message, "error").get("message"), default="refused")
            if number is not None and isinstance(message, dict) and message.get("id") == number:
                return message
            if time.monotonic() > end + 1:  # it sends without end
                raise ValueError("The answer makes no sense")

    def _changed(self, event):
        """A light has another state ("s"), attributes ("a") or context ("c")."""
        for entity, change in (*net.part(event, "a").items(), *net.part(event, "c").items()):
            if not _ENTITY.fullmatch(entity) or entity not in self.known:
                continue
            old, new = self.known[entity], net.part(change, "+") or net.part(change)
            context = new.get("c", {})
            self.known[entity] = {
                "entity_id": entity, "state": new.get("s", old.get("state")),
                "attributes": {k: v for k, v in {**net.part(old, "attributes"), **net.part(new, "a")}.items() if k not in net.part(change, "-", "a", kind=list)},
                "context": {**net.part(old, "context"), **(context if isinstance(context, dict) else {"id": context})}}
            if new.get("s") == "on" and self.last.get(entity):
                self.shone.add(entity)
            elif new.get("s") == "off" and entity in self.shone:
                self.shone.discard(entity)
                self.quit[entity] = any(light == entity for light, _ in self.open.values())  # then the open call can light it again

    def locked(work):
        """After any trouble here nobody knows what is still under way, so all lights then get a new connection."""
        def inner(self, *what, **how):
            with self.lock:
                if self.broken:
                    raise ConnectionError("The connection was closed")
                try:
                    return work(self, *what, **how)
                except net.Busy:
                    raise
                except net.TROUBLE:
                    self.broken = True
                    raise
        return inner

    @locked
    def states(self, age=FRESH):
        """{entity: state} of all lights, at most `age` seconds old."""
        self._collect()
        if time.monotonic() - self.asked > age:  # ponytail: this lists all of Home Assistant; subscribe to all lights if someone has 10000 entities
            answer = self._collect(self._ask("get_states"), 5)
            if answer.get("success") is not True:
                raise ValueError("Home Assistant does not tell its lights")
            self.known = {state["entity_id"]: state for state in net.part(answer, "result", kind=list)
                          if isinstance(state, dict) and _ENTITY.fullmatch(net.text(state.get("entity_id"), 100))}
            self.asked = time.monotonic()
        return self.known

    @locked
    def follow(self, entity):
        self._ask("subscribe_entities", entity_ids=[entity])  # ponytail: until the connection ends, also if this light is removed

    @locked
    def light(self, entity, on, wait=False, **values):
        """The only thing that is ever called: light.turn_on and light.turn_off of one entity."""
        self._collect()
        if on and entity in self.quit and net.part(self.known, entity).get("state") == "off":
            return  # since the last check()
        since = [at for light, at in self.open.values() if light == entity]
        if since and not wait:
            if time.monotonic() - min(since) > 20:
                raise TimeoutError("Home Assistant does not answer")
            raise net.Busy("The light is still changing")
        self.failed.pop(entity, None)
        lit, before = on and values.get("brightness", 255) >= DIM, self.last.get(entity, True)
        self.last[entity] = lit
        if not lit:
            self.shone.discard(entity)
        elif before and net.part(self.known, entity).get("state") == "on":  # not after black, whose "off" can still be on its way
            self.shone.add(entity)
        number = self._ask("call_service", entity, domain="light", service="turn_on" if on else "turn_off", service_data=values,
                           target={"entity_id": entity})
        if wait:
            self._collect(number, 3)
            self.asked = float("-inf")  # so that nobody takes our last color for the light's own

    def close(self):
        self.socket.close()


def lights(address, port, door, key):
    home, result = Home.join(door, address, port, key), []
    try:
        for entity, state in home.states().items():
            about = net.part(state, "attributes")
            modes = [mode for mode in net.part(about, "supported_color_modes", kind=list) if isinstance(mode, str)]
            if modes and modes != ["onoff"]:  # those are often relays, which wear out
                name, color = net.text(about.get("friendly_name"), default=entity), any(mode in _MODES for mode in modes)
                result.append({"id": store.ident("homeassistant", address, port, entity), "family": "homeassistant", "address": address,
                               "port": port, "door": door, "ref": entity, "count": 1, "length": 60, "mode": "color" if color else "white",
                               "name": name, "firmware": home.version, "facts": [
                                   ["Name", name], ["Entity", entity], ["Light", "color" if color else "white"], ["Home Assistant", home.version]]})
    finally:
        home.leave()
    return result


class Light(NetworkLight):
    feed = "maker"
    proof = PROGRAM
    keeps = "unknown"  # any lamp of any maker can be behind it
    rate, calm, delay, asks = 1., 6, .5, True   # the middle of a transition of a second
    home = None

    def _state(self, **how):
        state = self.home.states(**how).get(self.entry["ref"])
        if state is None:
            raise net.Refused("Home Assistant does not have this light any more. Remove it")
        if state.get("state") not in ("on", "off"):
            raise OSError("Home Assistant cannot reach this light")
        return state

    def open(self):
        self.home = Home.join(self.entry["door"], self.entry["address"], self.entry["port"], self.key)
        state = self._state(age=2)
        self.home.follow(self.entry["ref"])
        if state["state"] == "off" and not any(net.part(state, "context").get(who) for who in ("user_id", "parent_id")):
            self.known.on = False  # nobody can be named for it: after a new start of Home Assistant some lights are off that nobody switched off
        self.fades = bool(int(net.number(net.part(state, "attributes").get("supported_features"), 0, 1 << 30, 0)) & _FADES)
        return self._told(state)

    @staticmethod
    def _told(state):
        about = net.part(state, "attributes")
        if state["state"] == "off":
            return {}
        mode, before = about.get("color_mode"), {}
        if type(about.get("brightness")) is int:
            before["brightness"] = net.number(about["brightness"], 0, 255)
        if mode in _MODES:
            before[mode + "_color"] = [net.number(v, 0, 360) for v in net.part(about, mode + "_color", kind=list)]
        elif mode == "color_temp":
            before["color_temp_kelvin"] = net.number(about.get("color_temp_kelvin"), 500, 20000, 3000)
        elif mode == "white":
            before["white"] = before.pop("brightness", 255)
        if net.text(about.get("effect")).lower() not in ("", "off", "none"):
            before["effect"] = net.text(about["effect"])
        return before

    def check(self):
        state = self._state()
        if self.entry["ref"] in self.home.failed:
            raise OSError(self.home.failed[self.entry["ref"]])
        relit = self.home.quit.get(self.entry["ref"])
        if relit and state["state"] == "on":
            self.home.light(self.entry["ref"], False)
            self.home.last.pop(self.entry["ref"])  # this black is not one of ours, after which a late "off" can come
        if self.home.quit.pop(self.entry["ref"], None) is not None and (relit or state["state"] == "off"):
            self.leave(OFF)
            return None
        if state["state"] == "off" and 0 < max(self.known.frame or b"\0") < DIM:
            return None
        return self._told(state)

    def away(self, state):
        return OFF if not state else CHOSEN if "effect" in state else ""

    def shows(self, state, frame):
        top = max(frame)
        if not state or not top:
            return not state and not top
        color = state.get("rgb_color") or "hs_color" in state and [255 * v for v in colorsys.hsv_to_rgb(state["hs_color"][0] / 360, state["hs_color"][1] / 100, 1)]
        if not color and self.entry["mode"] == "color":
            return None if any(key.endswith("_color") for key in state) else False
        return abs(state.get("brightness", 0) - top) < 4 and (not color or all(abs(a - v * 255 / top) < 4 for a, v in zip(color, frame)))

    def show(self, frame):
        self.rate = min(1., TOTAL / max(1, self.home.users))
        top, values = max(frame), {"transition": 1} if self.fades else {}
        if top:
            values["brightness"] = top
            if self.entry["mode"] == "color":
                values["rgb_color"] = [round(v * 255 / top) for v in frame]
        self.home.light(self.entry["ref"], top > 0, **values)

    def restore(self, before):
        allowed = ("brightness", "white", "color_temp_kelvin", "effect", *(mode + "_color" for mode in _MODES))
        self.home.light(self.entry["ref"], bool(before), wait=True, **{k: v for k, v in before.items() if k in allowed})

    def shut(self):
        if self.home:
            self.home.leave()
            self.home = None
