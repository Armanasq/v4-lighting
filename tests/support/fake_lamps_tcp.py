"""Simulated lights for tests: Yeelight, Kasa and Elgato. No real device, only loopback addresses. `selfcheck()`, or run this file as
unshare -rn sh -c 'ip link set lo up && python3 tests/support/fake_lamps_tcp.py'

Written from the maker's document and other projects' sources and not from this project's drivers, so that the two can disagree:
"Yeelight WiFi Light Inter-Operation Specification" ("spec"), python-yeelight 0.7.17 (BSD), python-kasa (GPL-3.0-or-later: only facts were
taken), frenck/python-elgato (MIT) and OpenRGB (GPL-2.0-or-later: only facts were taken). L numbers are lines of those files.

Every light keeps `heard`, a list of (time, method or path, params), and `wrong`, plain text for each message that a light of this model
must not get. A light may obey a message and still note it. `state` is in the light's own words. `silent` = True: it hears, but neither
answers nor obeys. shown() is the light it gives, as in fake_lamps_net.py. "Decided:" marks what the sources leave open.
"""
import colorsys
import http.server
import json
import re
import socket
import struct
import threading
import time

from fake_lamps_net import BLACK, _light, _Network


class _Refused(Exception):
    """A message that the light refuses: why, and what the light answers."""

    def __init__(self, why, code=None, text=None):
        super().__init__(why)
        self.code, self.text = code, text


def _need(name, value, low, high, kinds=(int,)):
    if type(value) not in kinds or not low <= value <= high:  # type(): true is no number
        raise _Refused(f"{name} {value!r} is not a number from {low} to {high}")


def _hsv(hue, saturation, level):
    return colorsys.hsv_to_rgb(hue / 360 % 1, saturation / 100, level / 100)


# ------------------------------------------------------------------------------------------------------------- Yeelight

_GROUP, _YEE_PORT = "239.255.255.250", 1982  # spec 3.1
# python-yeelight tests.py L85, L68, L51: what a white light, one with two whites and one with colors list as "support"
_YEE_WHITE = ("get_prop set_default set_power toggle set_bright set_scene cron_add cron_get cron_del start_cf stop_cf set_name set_adjust "
              "adjust_bright set_music")
_YEE_WHITES = _YEE_WHITE + " set_ct_abx adjust_ct"
_YEE_COLOR = _YEE_WHITES + " adjust_color set_rgb set_hsv"
_YEE_NEVER = {"set_default": "stores the state for the next power-on", "set_name": "stores a name", "cron_add": "sets a timer",
              "cron_get": "asks for a timer", "cron_del": "deletes a timer", "set_music": "makes the light connect to a computer",
              **dict.fromkeys(("set_adjust", "adjust_bright", "adjust_ct", "adjust_color"), "changes the light by an amount nobody states")}
_YEE_ONLY_ON = ("set_ct_abx", "set_rgb", "set_hsv", "set_bright", "start_cf")  # "Only accepted if ... currently in "on" state"


class Yeelight(_Network):
    """A Yeelight light: JSON lines on TCP 55443, search on UDP 1982. All of it is from the spec unless another source is named.

    `quota` is (messages a minute on one connection, on all together), `minute` its length in seconds: a test may change both.
    `support` replaces the list of methods. state holds the properties of table 4-2, all as strings.

    Decided: past the quota the light answers error -1 "client quota exceeded" (the words are in aio.py L33; no source has the code) and
    obeys nothing; what it refuses for that doesn't count. What is not in `support` gets the spec's -1 "unsupported method", every
    other refusal -5000 "general error" (main.py L857, L1040), a line that is no command -1 "invalid command" (aio.py L33); nothing
    changes then. The fifth connection is reset. The "props" message goes out before the answer, also to the one who asked, since a
    driver has to cope with it (main.py L820-851), and only with what changed.
    Decided: rgb gives hue and saturation only and "bright" the brightness (OpenRGB YeelightController.cpp L195-199). rgb 0 is refused: the
    spec allows it for set_rgb but not as a property, and OpenRGB says that the light doesn't respond to it (L145).
    Decided: a flow that ends has ended at once, one without end is an effect. Any color or scene ends a flow. A light without set_rgb,
    set_hsv or set_ct_abx refuses such scenes too. The range of whites begins at 2700 for the models of main.py L51-300 that begin there.
    Decided: a search by broadcast gets no answer and is noted, as the spec only names the group. One sent to the light's address may
    name that address as HOST, as python-yeelight does and the spec forbids. The last line may lack its end, which is noted.
    """

    def __init__(self, address, broadcast, model="color", support=None, state=None):
        super().__init__(address, broadcast, _YEE_PORT)
        white, whites = re.match("mono|lamp3$", model), re.match("ceil|ct|lamp", model)
        self.support = (support or (_YEE_WHITE if white else _YEE_WHITES if whites else _YEE_COLOR)).split()
        self.model, self.quota, self.minute, self._address, self._times = model, (60, 144), 60.0, address, []
        self.whites = (1700 if re.match("color[1245]?$|bslamp|strip1$|stripe$", model) else 2700, 6500)
        self.id = f"0x{int.from_bytes(socket.inet_aton(address), 'big'):016x}"
        self.state = {"power": "on", "bright": "100", "flowing": "0", "flow_params": "", "delayoff": "0", "music_on": "0", "name": ""}
        if "set_ct_abx" in self.support:  # the values of the answer in 3.1
            self.state.update(color_mode="2", ct="4000")
        if "set_rgb" in self.support:
            self.state.update(rgb="16711680", hue="100", sat="35")
        if "bg_set_power" in self.support:
            self.state.update(bg_power="off", bg_bright="100", bg_flowing="0", bg_flow_params="", bg_lmode="2", bg_ct="4000",
                              bg_rgb="16711680", bg_hue="100", bg_sat="35")
        self.state.update({k: str(v) for k, v in (state or {}).items()})
        self.grouped = True  # whether it hears the group: not every network lets it
        try:
            group = self._socket(socket.SOCK_DGRAM, _GROUP, _YEE_PORT)
            self._udp.append(group)
            group.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(_GROUP) + socket.inet_aton(address))
        except OSError:
            self.grouped = False
        self._listener = self._socket(socket.SOCK_STREAM, address, 55443)
        self._listener.listen(8)
        self._start()

    def _datagram(self, data, send, everybody):
        lines = data.decode("latin-1").split("\r\n")
        self.heard.append((time.monotonic(), lines[0], lines[1:]))
        headers = {name.strip().lower(): value.strip() for name, _, value in (line.partition(":") for line in lines[1:])}
        good = lines[0] == "M-SEARCH * HTTP/1.1" and headers.get("man") == '"ssdp:discover"' and headers.get("st") == "wifi_bulb" and \
            headers.get("host", f"{_GROUP}:1982") in (f"{_GROUP}:1982", f"{self._address}:1982")
        if everybody or not good:
            self.wrong.append(f"search {'by broadcast' if good else 'in a wrong form'}, no light answers it: {data!r}")
            return
        if lines[-1]:
            self.wrong.append(f"search whose last line does not end with 0d 0a: {data!r}")
        if not self.silent:
            names = "power", "bright", "color_mode", "ct", "rgb", "hue", "sat", "name"
            values = "".join(f"{k}: {self.state.get(k, '0')}\r\n" for k in names)
            send((f"HTTP/1.1 200 OK\r\nCache-Control: max-age=3600\r\nDate: \r\nExt: \r\nLocation: yeelight://{self._address}:55443\r\n"
                  f"Server: POSIX UPnP/1.0 YGLC/1\r\nid: {self.id}\r\nmodel: {self.model}\r\nfw_ver: 18\r\n"
                  f"support: {' '.join(self.support)}\r\n{values}").encode())

    def _turn(self):
        super()._turn()
        for s in list(self._streams)[4:]:
            self.wrong.append("a fifth connection at the same time")
            s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))  # close() resets it
            self._drop(s, "the light refused the connection")

    def _stream(self, s, buffer):
        while True:
            while buffer[:1] == b" ":  # python-yeelight sends a space after each message, for some firmware (main.py L808-810)
                del buffer[0]
            line, end, _ = buffer.partition(b"\r\n")
            if not end:
                return
            del buffer[:len(line) + 2]
            answer = self._line(s, bytes(line))
            if answer:
                s.sendall(json.dumps(answer, separators=(",", ":")).encode() + b"\r\n")

    def _line(self, s, line):
        now = time.monotonic()
        try:
            message = json.loads(line)
            number, method, params = message["id"], message["method"], message["params"]
            if type(number) is not int or not isinstance(method, str) or not isinstance(params, list):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            self.heard.append((now, None, line))
            self.wrong.append(f"not a JSON line with id, method and params: {line!r}")
            return None if self.silent else {"id": 0, "error": {"code": -1, "message": "invalid command"}}
        self.heard.append((now, method, params))
        if self.silent:
            return None
        before = dict(self.state)
        try:
            self._times = [t for t in self._times if now - t[0] < self.minute]
            if len(self._times) >= self.quota[1] or sum(t[1] is s for t in self._times) >= self.quota[0]:
                raise _Refused(f"more than {self.quota[0]} messages a minute on a connection or {self.quota[1]} in all", -1,
                               "client quota exceeded")
            self._times.append((now, s))
            result = self._do(method, params)
        except _Refused as problem:
            self.wrong.append(f"{method} {params}: {problem}")
            self.state.clear()
            self.state.update(before)
            return {"id": number, "error": {"code": problem.code or -5000, "message": problem.text or "general error"}}
        self._tell({k: v for k, v in self.state.items() if before.get(k) != v})
        return {"id": number, "result": result}

    def change(self, **state):
        """What someone else does, by its remote or another program: every connection hears of it."""
        self.state.update(state)
        self._tell(state)

    def _tell(self, changed):
        if changed:
            for other in list(self._streams):
                try:
                    other.sendall(json.dumps({"method": "props", "params": changed}, separators=(",", ":")).encode() + b"\r\n")
                except OSError:
                    pass  # _turn sees that it is closed

    def _do(self, method, params):
        if method not in self.support:
            raise _Refused("not in the light's support list", -1, "unsupported method")
        part, name = ("bg_", method[3:]) if method.startswith("bg_") else ("", method)
        if name in _YEE_NEVER:
            raise _Refused(_YEE_NEVER[name])
        s = self.state
        if name == "get_prop":
            if not params or not all(isinstance(p, str) for p in params):
                raise _Refused("wants the names of properties")
            return [s.get(p, "") for p in params]
        if name in _YEE_ONLY_ON and s[part + "power"] != "on":
            raise _Refused("only accepted while the light is on")
        if name in ("toggle", "dev_toggle", "stop_cf"):
            if params:  # python-yeelight does so with toggle (main.py L303-351), so real lights bear it
                self.wrong.append(f"{method} {params}: the spec gives it no parameters")
            for each in ("", "bg_") if name == "dev_toggle" else (part,):
                if name == "stop_cf":
                    s[each + "flowing"] = "0"
                else:
                    s[each + "power"] = "off" if s[each + "power"] == "on" else "on"
        elif name == "start_cf":
            self._flow(part, params)
        elif name == "set_scene":
            self._scene(part, params)
        elif name in ("set_ct_abx", "set_rgb", "set_hsv", "set_bright", "set_power"):
            size = 4 if name == "set_hsv" else 3
            if len(params) != size and (name, len(params)) != ("set_power", 4):
                raise _Refused(f"wants {size} parameters")
            values, (effect, duration), mode = params[:size - 2], params[size - 2:size], params[size:]
            if effect not in ("sudden", "smooth"):
                raise _Refused("the effect is neither sudden nor smooth")
            _need("duration", duration, 30 if effect == "smooth" else 0, 1 << 31)
            if name == "set_bright":
                self._bright(part, *values)
            elif name != "set_power":
                self._look(part, name, *values)
            elif values[0] not in ("on", "off"):
                raise _Refused("power is neither on nor off")
            else:
                s[part + "power"] = values[0]
                if mode:  # Decided: a flow or the night light (4, 5) shows no color of ours
                    _need("mode", mode[0], 0, 3)
                    if mode[0]:
                        s[part + "lmode" if part else "color_mode"] = {1: "2", 2: "1", 3: "3"}[mode[0]]
        else:
            raise _Refused("not simulated")
        return ["ok"]

    def _bright(self, part, bright):
        _need("brightness", bright, 1, 100)
        self.state[part + "bright"] = str(bright)

    def _look(self, part, method, *values):
        if part + method not in self.support:
            raise _Refused(f"the light doesn't support {part + method}", -1, "unsupported method")
        names, mode = {"set_rgb": (("rgb",), "1"), "set_ct_abx": (("ct",), "2"), "set_hsv": (("hue", "sat"), "3")}[method]
        if len(values) != len(names):
            raise _Refused("wrong number of parameters")
        for name, value in zip(names, values):
            _need(name, value, *{"rgb": (1, 0xFFFFFF), "ct": self.whites, "hue": (0, 359), "sat": (0, 100)}[name])
            self.state[part + name] = str(value)
        self.state.update({part + "flowing": "0", part + "lmode" if part else "color_mode": mode})

    def _scene(self, part, params):
        kind, *values = params or [None]
        self.state[part + "power"] = "on"  # accepted on and off, and turns the light on
        if kind == "cf":
            return self._flow(part, values)
        if kind not in ("color", "hsv", "ct", "auto_delay_off") or len(values) != (3 if kind == "hsv" else 2):
            raise _Refused("unknown scene or wrong number of parameters")
        if kind == "auto_delay_off":
            self._bright(part, values[0])
            _need("minutes", values[1], 1, 60)
            self.state["delayoff"] = str(values[1])
            return
        *color, bright = values
        self._look(part, {"color": "set_rgb", "hsv": "set_hsv", "ct": "set_ct_abx"}[kind], *color)
        self._bright(part, bright)

    def _flow(self, part, params):
        if len(params) != 3 or not isinstance(params[2], str):
            raise _Refused("wants count, action and the flow as text")
        count, action, text = params
        _need("count", count, 0, 1 << 31)
        _need("action", action, 0, 2)
        try:
            numbers = [int(n) for n in text.split(",")]
        except ValueError:
            raise _Refused("a flow is numbers with commas between them") from None
        if len(numbers) % 4:
            raise _Refused("a flow has four numbers for each step")
        steps = [numbers[i:i + 4] for i in range(0, len(numbers), 4)]

        def apply(step):
            duration, mode, value, bright = step
            _need("duration of a step", duration, 50, 1 << 31)
            if mode not in (1, 2, 7):
                raise _Refused(f"unknown kind of step {mode}")
            if mode != 7:
                self._look(part, "set_rgb" if mode == 1 else "set_ct_abx", value)
                if bright != -1:
                    self._bright(part, bright)

        before = dict(self.state)
        for step in steps:  # also the steps that a small count never reaches must be right
            apply(step)
        self.state.update(before)
        if not count:
            self.state.update({part + "flowing": "1", part + "flow_params": f"{count},{action},{text}"})
            return
        for i in range(max(0, count - 2 * len(steps)), count):  # what came earlier is painted over
            apply(steps[i % len(steps)])
        if action == 0:
            self.state.update(before)
        self.state[part + "flowing"] = "0"
        if action == 2:
            self.state[part + "power"] = "off"

    def shown(self, part=""):
        """The light it gives; shown("bg_") is the background light of a ceiling lamp."""
        s = self.state
        if s[part + "power"] != "on":
            return BLACK
        level, mode = int(s[part + "bright"]), s.get(part + "lmode" if part else "color_mode")
        if s[part + "flowing"] == "0" and mode == "3":
            return _hsv(int(s[part + "hue"]), int(s[part + "sat"]), level)
        if s[part + "flowing"] == "0" and mode == "1":
            rgb = int(s[part + "rgb"]).to_bytes(3, "big")
            return _light([c / max(rgb) for c in rgb], 0, level / 100)
        return _light((1, 1, 1), 0, level / 100)


# ----------------------------------------------------------------------------------------------------------------- Kasa

_KASA_WHITES = {"LB130": (2500, 9000), "LB120": (2700, 6500), "LB230": (2500, 9000), "KB130": (2500, 9000), "KL130": (2500, 9000),
                "KL125": (2500, 6500), "KL135": (2500, 9000), "KL120(EU)": (2700, 6500), "KL120(US)": (2700, 5000), "KL400": (2500, 9000),
                "KL420": (2500, 9000), "KL430": (2500, 9000)}  # iotbulb.py L83-96
_KASA_SERVICES = {False: ("smartlife.iot.smartbulb.lightingservice", "transition_light_state"),  # iotbulb.py L212, iotlightstrip.py
                  True: ("smartlife.iot.lightStrip", "set_light_state")}


def _xor(data, back=False):
    """The bytes with each one changed by the coded one before it, the first by 171 (xortransport.py); back=True decodes."""
    key, out = 171, bytearray()
    for byte in data:
        out.append(key ^ byte)
        key = byte if back else out[-1]
    return bytes(out)


class Kasa(_Network):
    """A Kasa bulb or strip of the generation on port 9999: TCP with 4 length bytes, UDP without them (discover.py L336).

    state: on_off, hue, saturation, brightness, color_temp, mode. `enabled`: an effect is running (`effect`, only strips).
    What a message does is from fakeprotocol_iot.py L350-399, the shape of the answers from kl430.json; the bulb has the same shape without
    "length" and "lighting_effect_state" (no example of a bulb was at hand).

    Decided: a setting is answered with the new light_state and err_code 0. A value it refuses, or an unknown command of a module it has,
    gets err_code -1323 (fakeprotocol_iot.py L93) and changes nothing. UDP only answers get_sysinfo. What is no JSON gets no answer.
    Decided: "ignore_default" has to be there, as python-kasa always sends it (iotbulb.py L352-361). Without a 1 a light that was off
    turns on in its earlier state and not in the color of the message. OpenRGB never sends it (KasaSmartController.h L42-46).
    Decided: a "color_temp" other than 0 shows white, whatever hue and saturation are. An active effect shows white at its brightness.
    """

    def __init__(self, address, broadcast, model="KL130(US)", strip=False, color=True, state=None, effect=False):
        super().__init__(address, broadcast, 9999)
        self.model, self.strip, self.color, self.enabled, self.effect_level = model, strip, color, bool(strip and effect), 100
        self.service, self.method = _KASA_SERVICES[bool(strip)]
        self.whites = next((v for k, v in _KASA_WHITES.items() if model.startswith(k)), (2700, 5000) if color else None)
        self.state = {"on_off": 1, "mode": "normal", "hue": 0, "saturation": 0, "color_temp": 2700 if self.whites else 0, "brightness": 15,
                      **(state or {})}
        self.mac = "CC32E5" + socket.inet_aton(address)[1:].hex().upper()
        self._listener = self._socket(socket.SOCK_STREAM, address, 9999)
        self._listener.listen(5)
        self._start()

    def _light_state(self):
        if self.state["on_off"]:
            return dict(self.state)
        return {"on_off": 0, "dft_on_state": {k: v for k, v in self.state.items() if k != "on_off"}}

    def _sysinfo(self):
        # The place and the name are made up. A test may look for them in what a driver writes down.
        info = {"active_mode": "none", "alias": "Name-of-this-light", "ctrl_protocols": {"name": "Linkie", "version": "1.0"},
                "description": f"Kasa Smart Light{' Strip' if self.strip else ''}, {'Multicolor' if self.color else 'Dimmable'}",
                "dev_state": "normal", "deviceId": (self.mac * 4)[:40], "disco_ver": "1.0", "err_code": 0, "hwId": "0" * 32,
                "hw_ver": "1.0", "is_color": int(self.color), "is_dimmable": 1, "is_factory": False,
                "is_variable_color_temp": int(bool(self.whites)),
                "latitude_i": 123456, "light_state": self._light_state(), "longitude_i": -654321, "mic_mac": self.mac,
                "mic_type": "IOT.SMARTBULB", "model": self.model, "oemId": "0" * 32, "preferred_state": [], "rssi": -44, "status": "new",
                "sw_ver": "1.0.10 Build 200522 Rel.104340"}
        if self.strip:
            info.update(length=16, lighting_effect_state={"brightness": self.effect_level, "custom": 0, "enable": int(self.enabled),
                                                          "id": "bCTItKETDFfrKANolgldxfgOakaarARs", "name": "Flicker"})
        return info

    def _datagram(self, data, send, everybody):
        answer = self._answer(data, False)
        if answer:
            send(answer)

    def _stream(self, s, buffer):
        size = int.from_bytes(buffer[:4], "big")
        if len(buffer) >= 4 and size > 65535:
            self.wrong.append(f"announces {size} bytes: {bytes(buffer[:80]).hex(' ')}")
            return buffer.clear()
        if len(buffer) < 4 + size or len(buffer) < 4:
            return
        message, more = bytes(buffer[4:4 + size]), bytes(buffer[4 + size:])
        buffer.clear()
        if more:  # OpenRGB sends 4 too many (KasaSmartController.cpp L309), so real lights bear it
            self.wrong.append(f"{len(more)} bytes after the announced end, or the next message before the answer: {more[:80].hex(' ')}")
        answer = self._answer(message, True)
        if answer:
            s.sendall(len(answer).to_bytes(4, "big") + answer)

    def _answer(self, data, may_set):
        now, plain = time.monotonic(), _xor(data, True)
        try:
            request = json.loads(plain)
            commands = [(module, command, params) for module, inner in request.items() for command, params in inner.items()]
            if not commands:
                raise ValueError
        except (ValueError, AttributeError):
            self.heard.append((now, None, plain))
            self.wrong.append(f"not a coded JSON message with module and command: {data[:80].hex(' ')}")
            return None
        self.heard += [(now, f"{module}/{command}", params) for module, command, params in commands]
        if self.silent:
            return None
        answers = {}
        for module, command, params in commands:
            known = module in ("system", self.service)
            answer = {"err_code": -1323, "err_msg": "command not found"}
            if not may_set and command != "get_sysinfo":
                self.wrong.append(f"{module}/{command} by UDP, which is only for the search")
                continue
            if (module, command) == ("system", "get_sysinfo"):
                answer = self._sysinfo()
            elif (module, command) == (self.service, "get_light_state"):
                answer = {**self._light_state(), "err_code": 0}
            elif (module, command) == (self.service, self.method):
                try:
                    self._set(params)
                    answer = {**self._light_state(), "err_code": 0}
                except _Refused as problem:
                    self.wrong.append(f"{command} {params}: {problem}")
                    answer = {"err_code": -1323, "err_msg": "invalid argument"}
            elif not command.startswith("get_"):
                other = module == _KASA_SERVICES[not self.strip][0]
                self.wrong.append(f"{module}/{command}: " + (f"the service of a {'bulb' if self.strip else 'strip'}" if other else
                                                             "sets the light up, stores, restarts, starts an effect, or is unknown"))
            if known:
                answers.setdefault(module, {})[command] = answer
            else:
                answers[module] = {"err_code": -1, "err_msg": "module not support"}
        return _xor(json.dumps(answers, separators=(",", ":")).encode()) if answers else None

    def _set(self, params):
        if not isinstance(params, dict):
            raise _Refused("wants names and values")
        new = dict(params)
        for name, value in params.items():
            if name in ("on_off", "ignore_default"):
                _need(name, value, 0, 1)
            elif name == "transition_period" or name == "transition" and self.strip:  # python-kasa and OpenRGB
                _need(name, value, 0, 1 << 31)
            elif name in ("hue", "saturation"):
                if not self.color:
                    raise _Refused("a color for a light without colors")
                _need(name, value, 0, 360 if name == "hue" else 100)
            elif name == "brightness":
                _need(name, value, 0, 100)
            elif name == "color_temp":
                if value != 0 or type(value) is not int:
                    if not self.whites:
                        raise _Refused("a kind of white for a light that has only one")
                    _need(name, value, *self.whites)
            elif name != "mode" or value != "normal":
                raise _Refused(f"unknown value {name} {value!r}")
        ignore = new.pop("ignore_default", None)
        for name in ("transition_period", "transition"):
            new.pop(name, None)
        look = {"hue", "saturation", "brightness", "color_temp"} & set(new)
        if ignore is None:
            self.wrong.append(f"{self.method} {params}: without ignore_default")
        elif look and new.get("on_off") and not ignore:
            self.wrong.append(f"{self.method} {params}: ignore_default 0 with a color, the light may turn on in another one")
        if "on_off" not in new:
            self.wrong.append(f"{self.method} {params}: without on_off")
        if new.get("on_off") and not self.state["on_off"] and not ignore:
            new = {"on_off": 1}
        if self.enabled:
            if look - {"brightness"}:
                self.enabled = False
            elif "brightness" in new and new.get("on_off") != 0:  # the brightness of the effect, not of the color
                self.effect_level = new.pop("brightness")
        self.state.update(new)

    def shown(self):
        s = self.state
        if not s["on_off"]:
            return BLACK
        if self.enabled or s["color_temp"] or not self.color:
            return _light((1, 1, 1), 0, (self.effect_level if self.enabled else s["brightness"]) / 100)
        return _hsv(s["hue"], s["saturation"], s["brightness"])


# --------------------------------------------------------------------------------------------------------------- Elgato

class Elgato:
    """An Elgato Light Strip, or with another product name a Key Light: HTTP on port 9123. python-elgato elgato.py and elgato_models.py.

    state: on, brightness and either hue and saturation or temperature (mired). `heard` has e.g. "PUT /elgato/lights" and the body.

    Decided: a hue without a saturation, or the other way round, keeps the other one, or 0 if there is none; either ends a temperature,
    and a temperature ends them. PUT answers with the same as GET. A refusal is 400, an unknown path 404, each with "errors" as elgato.py
    L78-79 reads them. The connection is closed after each answer. Only a product with "Strip" in its name has colors. The numbers of
    accessory-info and lights/settings are made up, their names are those of elgato_models.py.
    """

    def __init__(self, address, broadcast, product="Elgato Light Strip", state=None):  # broadcast: as for the other lights, not used
        self.heard, self.wrong, self.silent, self.product, self.color = [], [], False, product, "Strip" in product
        self.state = {"on": 1, "brightness": 50, **({"hue": 0.0, "saturation": 100.0} if self.color else {"temperature": 200})}
        if state:
            self._merge(state)
        self.serial = "CW00" + socket.inet_aton(address).hex().upper()
        light = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version, timeout = "HTTP/1.1", 5

            def answer(self):
                size = self.headers.get("Content-Length")
                body = self.rfile.read(int(size)) if (size or "").isdigit() else None
                status, reply = light._answer(self.command, self.path, body)
                self.close_connection = True
                if not status:
                    while light.silent:
                        time.sleep(0.05)
                    return  # closed without an answer
                reply = json.dumps(reply, separators=(",", ":")).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(reply)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(reply)

            do_GET = do_PUT = do_POST = do_DELETE = do_PATCH = answer

            def log_message(self, *_):
                pass

        self._server = http.server.ThreadingHTTPServer((address, 9123), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, args=(0.05,), daemon=True)
        self._thread.start()

    def _lights(self):
        return {"numberOfLights": 1, "lights": [self.state]}

    def _answer(self, method, path, body):
        try:
            params = json.loads(body) if body else None
        except ValueError:
            params = body
        self.heard.append((time.monotonic(), f"{method} {path}", params))
        if self.silent:
            return 0, None
        if method == "GET":
            replies = {"/elgato/lights": self._lights(), "/elgato/accessory-info": {
                "productName": self.product, "hardwareBoardType": 70 if self.color else 53, "hardwareRevision": "1",
                "firmwareBuildNumber": 211, "firmwareVersion": "1.0.4", "serialNumber": self.serial, "displayName": "Name-of-this-light",
                "features": ["lights"],
                "wifi-info": {"ssid": "Name-of-this-network", "frequencyMHz": 2437, "rssi": -52}}, "/elgato/lights/settings": {
                "powerOnBehavior": 1, "powerOnBrightness": 40, "switchOnDurationMs": 150, "switchOffDurationMs": 400,
                "colorChangeDurationMs": 150,
                **({"powerOnHue": 40.0, "powerOnSaturation": 15.0} if self.color else {"powerOnTemperature": 213})}}
            return (200, replies[path]) if path in replies else (404, {"errors": [{"message": "not found"}]})
        try:
            if (method, path) != ("PUT", "/elgato/lights"):
                raise _Refused("sets the light up, stores, restarts, blinks, or is unknown")
            self._set(params)
        except _Refused as problem:
            self.wrong.append(f"{method} {path} {params}: {problem}")
            return 400, {"errors": [{"message": "refused"}]}
        return 200, self._lights()

    def _set(self, params):
        lights = params.get("lights") if isinstance(params, dict) else None
        if not isinstance(lights, list) or len(lights) != 1 or not isinstance(lights[0], dict) or \
                params != {"numberOfLights": 1, "lights": lights}:
            raise _Refused("wants numberOfLights 1 and one light in lights")
        new = lights[0]
        if not new:
            raise _Refused("nothing to set")
        limits = {"on": (0, 1), "brightness": (0, 100), "temperature": (143, 344)}  # elgato.py L423-467
        if self.color:
            limits.update(hue=(0, 360, (int, float)), saturation=(0, 100, (int, float)))
        for name, value in new.items():
            if name not in limits:
                raise _Refused(f"{name} is not for this light")
            _need(name, value, *limits[name])
        if "temperature" in new and {"hue", "saturation"} & set(new):
            raise _Refused("a temperature together with a color")
        self._merge(new)

    def _merge(self, new):
        state = {**self.state, **new}
        if "temperature" in new:
            state = {k: v for k, v in state.items() if k not in ("hue", "saturation")}
        elif {"hue", "saturation"} & set(new):
            state.pop("temperature", None)
            state = {"hue": 0.0, "saturation": 0.0, **state}
        self.state = state

    def shown(self):
        s = self.state
        if not s["on"]:
            return BLACK
        return _light((1, 1, 1), 0, s["brightness"] / 100) if "temperature" in s else _hsv(s["hue"], s["saturation"], s["brightness"])

    def stop(self):
        self.silent = False
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(2)


# Messages whose effect is known without this file, one light each. Class, its arguments, the messages, the light it shows, how many
# notes in `wrong`, a piece of the last answer, where it is from.
_RGB = '{"id":1,"method":"set_rgb","params":[255, "smooth", 500]}'
_SEARCH = 'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1982\r\nMAN: "ssdp:discover"\r\nST: wifi_bulb\r\n'
_BULB = '{"smartlife.iot.smartbulb.lightingservice":{"transition_light_state":%s}}'
_STRIP = '{"smartlife.iot.lightStrip":{"set_light_state":%s}}'
_KASA_RED = '{"hue":0,"saturation":100,"color_temp":0,"brightness":50,"on_off":1,"ignore_default":1}'
_OFF, _KEY, _EG = 'state={"on_off": 0, "brightness": 80}', 'product="Elgato Key Light"', '{"numberOfLights": 1, "lights": [%s]}'
KNOWN = [
    ("Yeelight", 'state={"bright": 50}', [_RGB], (0, 0, .5), 0, '{"id":1,"result":["ok"]}', "spec set_rgb, quoted"),
    ("Yeelight", 'state={"power": "off"}', [_RGB], BLACK, 1, "error", "spec set_rgb NOTE"),
    ("Yeelight", 'state={"power": "off"}', ['{"id":1,"method":"set_scene", "params": ["color", 65280, 70]}'], (0, .7, 0), 0, "ok",
     "spec, quoted"),
    ("Yeelight", "", ['{"id":1,"method":"set_scene", "params": ["hsv", 300, 70, 100]}'], (1, .3, 1), 0, "ok", "spec, quoted"),
    ("Yeelight", "", ['{"id":1, "method":"set_scene", "params":["ct", 5400, 100]}'], (1, 1, 1), 0, "ok", "spec, quoted"),
    ("Yeelight", "", ['{"id":1,"method":"set_scene","params":["cf",0,0,"500,1,255,100,1000,1,16776960,70"]}'], (1, 1, 1), 0, "ok",
     "spec, quoted"),
    ("Yeelight", "",
     ['{"id":1,"method":"start_cf","params":[ 4, 2, "1000, 2, 2700, 100, 500, 1, 255, 10, 5000, 7, 0,0, 500, 2, 5000, 1"]}'],
     BLACK, 0, "ok", "spec, quoted: 4 changes, then off"),
    ("Yeelight", "", ['{"id":1,"method":"start_cf","params":[1,1,"50,1,8388608,25"]}'], (.25, 0, 0), 0, "ok",
     "OpenRGB L225-243, by hand: 800000"),
    ("Yeelight", "", ['{"id":1,"method":"get_prop","params":["power", "not_exist", "bright"]}'], (1, 1, 1), 0,
     '{"id":1,"result":["on","","100"]}', "spec, quoted"),
    ("Yeelight", 'model="mono"', [_RGB], (1, 1, 1), 1, '{"id":1,"error":{"code":-1,"message":"unsupported method"}}', "spec 4.2, 3.1"),
    ("Yeelight", "", ['{"id":1,"method":"set_bright","params":[0, "smooth", 500]}'], (1, 1, 1), 1, "error", "spec: 1 to 100"),
    ("Yeelight", "", ['{"id":1,"method":"set_bright","params":[50, "smooth", 20]}'], (1, 1, 1), 1, "error", "spec: at least 30 ms"),
    ("Yeelight", "", ['{"id":1,"method":"set_default","params":[]}'], (1, 1, 1), 1, "error", "stores the state"),
    ("Yeelight", "", ["search " + _SEARCH], (1, 1, 1), 0, "Location: yeelight://127.0.0.71:55443\r\n", "spec 3.1, quoted"),
    ("Yeelight", "", ["search " + _SEARCH.replace('"', "")], (1, 1, 1), 1, None, "spec 3.1: silently dropped"),

    ("Kasa", "", [_BULB % _KASA_RED], (.5, 0, 0), 0, '"err_code":0', "iotbulb.py L352-425"),
    ("Kasa", _OFF, [_BULB % _KASA_RED], (.5, 0, 0), 0, '"err_code":0', "the same, turned on into this color"),
    ("Kasa", _OFF, [_BULB % _KASA_RED.replace(',"ignore_default":1', "")], (.8, .8, .8), 1, '"err_code":0', "iotbulb.py L352-361"),
    ("Kasa", "", [_BULB % '{"on_off":0,"ignore_default":1}', '{"system":{"get_sysinfo":{}}}'], BLACK, 0,
     '"light_state":{"on_off":0,"dft_on_state":{', "iotbulb.py light_state"),
    ("Kasa", "", [_STRIP % _KASA_RED], (.15,) * 3, 1, '{"smartlife.iot.lightStrip":{"err_code":-1,"err_msg":"module not support"}}',
     "kl430.json the other way round"),
    ("Kasa", 'model="KL430(US)", strip=True, effect=True', [_STRIP % _KASA_RED.replace('"hue":0', '"hue":240')], (0, 0, .5), 0,
     '"err_code":0', "fakeprotocol_iot.py L350-365"),
    ("Kasa", 'model="KL430(US)", strip=True, effect=True', [_STRIP % '{"brightness":30,"on_off":1,"ignore_default":1}'], (.3,) * 3, 0,
     '"err_code":0', "fakeprotocol_iot.py L365-373"),
    ("Kasa", "", [_BULB % _KASA_RED.replace("100", "101")], (.15,) * 3, 1, "err_code", "iotbulb.py: saturation 0 to 100"),
    ("Kasa", 'model="KL110(US)", color=False', [_BULB % _KASA_RED], (.15,) * 3, 1, "err_code", "iotbulb.py: does not support color"),
    ("Kasa", "", ['{"system":{"reboot":{"delay":1}}}'], (.15,) * 3, 1, "err_code", "iotdevice.py L613"),
    ("Kasa", "", ['search {"system":{"get_sysinfo":{}}}'], (.15,) * 3, 0, '"model":"KL130(US)"', "discover.py L423, L336"),

    ("Elgato", "", ["PUT lights " + _EG % '{"on": 1, "hue": 120, "saturation": 100, "brightness": 40}'], (0, .4, 0), 0,
     '"hue":120', "elgato.py L469"),
    ("Elgato", _KEY, ["PUT lights " + _EG % '{"on": 1, "temperature": 143, "brightness": 30}'], (.3,) * 3, 0,
     '"temperature":143', "elgato.py L460-464"),
    ("Elgato", _KEY, ["PUT lights " + _EG % '{"on": 1, "temperature": 2900, "brightness": 30}'], (.5,) * 3, 1, "errors",
     "OpenRGB ElgatoKeyLightController.cpp L95 sends this, elgato.py allows 143 to 344"),
    ("Elgato", _KEY, ["PUT lights " + _EG % '{"on": 1, "hue": 0, "saturation": 9}'], (.5,) * 3, 1, "errors", "no colors"),
    ("Elgato", "", ["PUT lights " + _EG % '{"temperature": 200, "hue": 5}'], (.5, 0, 0), 1, "errors", "elgato.py L423-425"),
    ("Elgato", "", ["PUT lights " + _EG % '{"on": 0}', "GET lights"], BLACK, 0, '"on":0', "elgato.py L439"),
    ("Elgato", "", ["PUT lights/settings " + '{"powerOnBehavior": 1}'], (.5, 0, 0), 1, "errors", "stores"),
    ("Elgato", "", ["POST restart"], (.5, 0, 0), 1, "errors", "elgato.py L382"),
    ("Elgato", "", ["GET accessory-info"], (.5, 0, 0), 0, '"productName":"Elgato Light Strip"', "elgato_models.py L238"),
    ("Elgato", "", ["GET lights/settings"], (.5, 0, 0), 0, '"powerOnBehavior":1', "elgato_models.py L283-310"),
]


def _ask(kind, message, address):
    """Send one message in the way of this kind of light and give the answer as text, None if there is none."""
    if message.startswith("search "):
        data, port = message[7:].encode(), 1982 if kind == "Yeelight" else 9999
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.5)
            s.sendto(data if kind == "Yeelight" else _xor(data), (address, port))
            try:
                answer, sender = s.recvfrom(4096)
            except socket.timeout:
                return None
        assert sender == (address, port), sender
        return (answer if kind == "Yeelight" else _xor(answer, True)).decode()
    with socket.create_connection((address, {"Yeelight": 55443, "Kasa": 9999, "Elgato": 9123}[kind]), 2) as s:
        if kind == "Elgato":
            method, path, *body = message.split(" ", 2)
            body = "".join(body)
            message = f"{method} /elgato/{path} HTTP/1.1\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n{body}"
        data = message.encode() + (b"\r\n" if kind == "Yeelight" else b"")
        if kind == "Kasa":
            data = len(data).to_bytes(4, "big") + _xor(data)
        s.sendall(data[:3])  # a piece of the message, then the rest
        time.sleep(0.01)
        s.sendall(data[3:])
        answer = b""
        while True:
            answer += s.recv(4096)
            if kind == "Yeelight" and answer.endswith(b"\r\n") and b'"id"' in answer:
                return answer.decode().split("\r\n")[-2]
            if kind == "Kasa" and len(answer) >= 4 and len(answer) == 4 + int.from_bytes(answer[:4], "big"):
                return _xor(answer[4:], True).decode()
            head, end, body = answer.partition(b"\r\n\r\n")
            size = re.search(rb"Content-Length: (\d+)", head)
            if kind == "Elgato" and end and size and len(body) == int(size[1]):
                return body.decode()


def selfcheck():
    """Send the messages of KNOWN to their lights and compare; then what takes more than one connection."""
    here, everybody = "127.0.0.71", "127.255.255.255"

    def yeelight(**more):
        return Yeelight(here, everybody, **more)

    def until(ready):
        for _ in range(200):
            if ready():
                return
            time.sleep(0.01)
        raise AssertionError("nothing happened for 2 s")

    def lines(s):
        """What comes in 0.2 s."""
        s.settimeout(0.2)
        data = b""
        try:
            while part := s.recv(4096):
                data += part
        except socket.timeout:
            pass
        return [json.loads(line) for line in data.split(b"\r\n") if line]

    # 171^7b = d0, d0^22 = f2, f2^73 = 81 by hand; the whole is softScheck's published message to a plug.
    assert _xor(b'{"system":{"set_relay_state":{"state":1}}}').hex() == \
        "d0f281f88bff9af7d5ef94b6c5a0d48bf99cf091e8b7c4b0d1a5c0e2d8a381f286e793f6d4eedfa2dfa2"
    for kind, arguments, messages, light, wrong, piece, source in KNOWN:
        lamp = eval(f"{kind}(here, everybody, {arguments})", globals(), locals())
        try:
            for message in messages:
                answer = _ask(kind, message, here)
            text = (kind, arguments, messages, source, answer, lamp.shown(), lamp.wrong)
            assert all(abs(a - b) < 0.005 for a, b in zip(lamp.shown(), light)), text
            assert len(lamp.wrong) == wrong, text
            assert answer is None if piece is None else piece in answer, text
            assert len(lamp.heard) == len(messages), text
        finally:
            lamp.stop()

    lamp = yeelight()  # two connections hear the change, as text and only what changed; the fifth is refused
    links = [socket.create_connection((here, 55443), 2) for _ in range(4)]
    try:
        until(lambda: len(lamp._streams) == 4)  # it takes one connection at a time
        links[0].sendall(b'{"id":7,"method":"set_bright","params":[10,"sudden",0]}\r\n ')  # with python-yeelight's space
        assert lines(links[0]) == [{"method": "props", "params": {"bright": "10"}}, {"id": 7, "result": ["ok"]}]
        assert lines(links[3]) == [{"method": "props", "params": {"bright": "10"}}] and not lamp.wrong, lamp.wrong
        try:
            with socket.create_connection((here, 55443), 2) as fifth:
                assert fifth.recv(10) == b""
        except ConnectionResetError:  # may come while it still connects
            pass
        until(lambda: lamp.wrong)
        assert len(lamp.wrong) == 1, lamp.wrong
        lamp.wrong.clear()
        assert len(lines(links[1])) == len(lines(links[2])) == 1  # they heard the change too
        links[1].sendall(b'{"id":%d,"method":"get_prop","params":["power"]}\r\n' * 61 % tuple(range(61)))
        answers = lines(links[1])
        assert [a["id"] for a in answers] == list(range(61)) and [("error" in a) for a in answers] == [False] * 60 + [True], answers[-2:]
        assert answers[-1]["error"]["message"] == "client quota exceeded" and len(lamp.wrong) == 1
        links[2].sendall(b'{"id":1,"method":"get_prop","params":["power"]}\r\n' * 60)
        links[3].sendall(b'{"id":1,"method":"get_prop","params":["power"]}\r\n' * 60)
        both = lines(links[2]) + lines(links[3])
        assert sum("result" in a for a in both) == 144 - 1 - 60, "144 in all"
    finally:
        lamp.stop()
        for link in links:
            link.close()

    lamps = [Yeelight(a, everybody) for a in (here, "127.0.0.72")]  # the search to the group reaches both
    try:
        if all(lamp.grouped for lamp in lamps):
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(here))
                s.settimeout(1)
                s.sendto(_SEARCH.encode(), (_GROUP, _YEE_PORT))
                assert {s.recvfrom(4096)[1] for _ in lamps} == {(here, 1982), ("127.0.0.72", 1982)}
        else:
            print("the group 239.255.255.250 can't be joined here: search to it not checked")
    finally:
        for lamp in lamps:
            lamp.stop()

    lamp = Kasa(here, everybody)  # OpenRGB's four bytes too many; UDP with length bytes; silence
    try:
        data = b'{"system":{"get_sysinfo":{}}}'
        with socket.create_connection((here, 9999), 2) as s:
            s.sendall(len(data).to_bytes(4, "big") + _xor(data) + bytes(4))
            assert len(s.recv(4096)) > 500 and len(lamp.wrong) == 1, lamp.wrong
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.3)
            for silent, sent in ((False, len(data).to_bytes(4, "big") + _xor(data)), (True, _xor(data))):
                lamp.silent = silent
                s.sendto(sent, (here, 9999))
                try:
                    raise AssertionError(s.recv(4096))
                except socket.timeout:
                    pass
        assert len(lamp.wrong) == 2 and len(lamp.heard) == 3, (lamp.wrong, lamp.heard)
    finally:
        lamp.stop()
    lamp = Elgato(here, everybody)
    try:
        lamp.silent = True
        with socket.create_connection((here, 9123), 2) as s:
            s.sendall(b"GET /elgato/lights HTTP/1.1\r\n\r\n")
            s.settimeout(0.3)
            try:
                raise AssertionError(s.recv(4096))
            except socket.timeout:
                pass
        assert [h[1] for h in lamp.heard] == ["GET /elgato/lights"] and not lamp.wrong
    finally:
        lamp.stop()
    print(f"{len(KNOWN)} known messages do what the sources say; quotas, connections, notifications, group and silence too")


if __name__ == "__main__":
    selfcheck()
