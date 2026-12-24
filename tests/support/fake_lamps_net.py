"""Simulated lights for tests: WiZ, Magic Home, BanlanX SP63x/SP64x and ELK-BLEDOM. No real device, only loopback addresses.

Written from other projects' sources and not from this project's drivers, so that the two can disagree. File names below are
those of the source projects: sbidy/pywizlight (MIT), lightinglibs/flux_led (LGPL: only facts were taken), monty68/uniled (MIT),
dave-code-ruiz/elkbledom (MIT), FergusInLondon/ELK-BLEDOM (no license: only facts were taken).

Every light keeps `heard` (all messages) and `wrong` (plain text for each message that a light of this model must not get).
shown() is the light it gives, 0..1 for red, green and blue. White light counts as equal parts of the three. An effect counts as
white too, because its colors can't be known. "Decided:" marks what the sources leave open.
Several lights on one computer only all hear a search if `broadcast` is 127.255.255.255; at 127.0.0.255 just the last one does.
"""
import base64
import colorsys
import hashlib
import hmac
import json
import queue
import re
import select
import socket
import threading
import time

BLACK = (0.0, 0.0, 0.0)


def _light(rgb, white=0.0, level=1.0):
    """Color and white parts of 0..1 as the light that is seen."""
    return tuple(min(1.0, c + white) * level for c in rgb)


class _Network:
    """Sockets of one light and the thread that serves them."""

    def __init__(self, address, broadcast, port):
        self.heard, self.wrong, self.silent, self._running = [], [], False, True
        self._udp = [self._socket(socket.SOCK_DGRAM, address, port), self._socket(socket.SOCK_DGRAM, broadcast, port)]
        self._listener, self._streams = None, {}

    @staticmethod
    def _socket(kind, address, port):
        s = socket.socket(socket.AF_INET, kind)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((address, port))
        return s

    def _start(self):
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self):
        while self._running:
            try:
                self._turn()
            except Exception as problem:  # whatever a test sends must not end the light
                self.wrong.append(f"message the simulated light can't read: {problem!r}")

    def _turn(self):
        sockets = self._udp + ([self._listener] if self._listener else []) + list(self._streams)
        for s in select.select(sockets, [], [], 0.05)[0]:
            if s in self._udp:
                data, sender = s.recvfrom(65535)
                # Always answered from the light's own address, also when asked by broadcast.
                self._datagram(data, lambda answer: self._udp[0].sendto(answer, sender), s is self._udp[1])
            elif s is self._listener:
                self._streams[s.accept()[0]] = [bytearray(), 0.0]
            else:
                try:
                    data = s.recv(4096)
                except OSError:
                    data = b""
                if data:
                    self._streams[s][0] += data
                    self._streams[s][1] = time.monotonic()
                    try:
                        self._stream(s, self._streams[s][0])
                    except OSError:
                        self._drop(s, "the connection broke")
                else:
                    self._drop(s, "the connection was closed")
        for s, (buffer, since) in list(self._streams.items()):
            if buffer and time.monotonic() - since > 1:
                self._unfinished(buffer, "nothing followed for a second")

    def _unfinished(self, buffer, why):
        if buffer:
            self.wrong.append(f"unfinished message {buffer.hex(' ')}: {why}")
            buffer.clear()

    def _drop(self, s, why):
        self._unfinished(self._streams.pop(s)[0], why)
        s.close()

    def stop(self):
        self._running = False
        self._thread.join(2)
        for s in self._udp + ([self._listener] if self._listener else []) + list(self._streams):
            s.close()


# ------------------------------------------------------------------------------------------------------------------ WiZ

_WIZ_RANGES = {"r": (0, 255), "g": (0, 255), "b": (0, 255), "c": (0, 255), "w": (0, 255),  # pywizlight bulb.py L117, L241-251
               "dimming": (1, 100), "temp": (1000, 10000), "speed": (10, 200), "ratio": (0, 100)}  # L312-322, L126, L131
_WIZ_SCENES = {0, 40, 1000, *range(1, 37), *range(201, 205), *range(256, 266)}  # pywizlight scenes.py; 0 is "no scene"
_WIZ_READS = ("getPilot", "getSystemConfig", "getModelConfig", "getUserConfig", "getPower")
_WIZ_MODEL = {"ps": 1, "pwmFreq": 1000, "pwmRange": [3, 100], "wcr": 30, "nowc": 1, "cctRange": [2200, 2700, 4800, 6500],
              "renderFactor": [171, 255, 75, 255, 43, 85, 0, 0, 0, 0]}  # tests/fake_bulb.py L10-22
_WIZ_MORE = {"ESP24_SHRGB_01": {"swHead": 0, "minDimLevel": 10}, "ESP25_SHRGB_01": {"swHead": 0, "minDimLevel": 1},
             "ESP25_MHORGB_01": {"swHead": 18, "minDimLevel": 10}}  # tests/fake_bulb.py L184-270, only what matters to a client


class Wiz(_Network):
    """A WiZ bulb. pywizlight tests/fake_bulb.py L10-22, L320-335, L884-1046; README L290-364, L409-481; discovery.py L18-61;
    signed answers tests/test_signing.py L45-96; the faulty firmware 1.39.1 is issue 222.

    Decided: a message without "state" leaves the bulb on or off as it is (the source's fake does so too). A value out of range is
    refused with -32602 and changes nothing, only a too low "dimming" is raised to the minimum. A signature may be 30 s old (the
    source's test; a real strip took 30 s and refused 60 s). Methods that set the bulb up or restart it are refused with -32601.
    `now` is the bulb's clock and may be replaced.
    """

    def __init__(self, address, broadcast, module="ESP01_SHRGB_03", firmware="1.25.0", key=None, state=None):
        super().__init__(address, broadcast, 38899)
        self.now = time.time
        self.module, self.firmware, self.key = module, firmware, key and bytes.fromhex(key)
        self.mac = "a8bb50" + socket.inet_aton(address)[1:].hex()
        self.model = {**_WIZ_MODEL, **_WIZ_MORE.get(module, {})}
        self.steps = None
        self.pilot = {"mac": self.mac, "rssi": -62, "src": "udp", "state": False, "sceneId": 0,  # tests/fake_bulb.py L904-922
                      "r": 255, "g": 127, "b": 0, "c": 0, "w": 0, "temp": 0, "dimming": 13, **(state or {})}
        self._start()

    def _mac(self, body):
        text = json.dumps(body, separators=(",", ":")).encode()
        return base64.b64encode(hmac.new(self.key, text, hashlib.sha256).digest()).decode()

    def _datagram(self, data, send, everybody):
        def answer(method, body, kind="result"):
            message = {"method": method, "env": "pro", kind: body}
            if self.key:
                message[kind] = {**body, "sigTs": int(self.now())}
                message["hmac"] = self._mac(message[kind])
            if not self.silent:
                send(json.dumps(message, separators=(",", ":")).encode())

        def refuse(method, code, text):
            answer(method, {"code": code, "message": text}, "error")

        try:
            message = json.loads(data.decode())
            method, params = message["method"], message.get("params", {})
            if not isinstance(method, str) or not isinstance(params, dict):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            self.heard.append((time.monotonic(), None, data))
            self.wrong.append(f"not a JSON message with a method: {data[:80]!r}")
            if not self.silent:
                send(b'{"env":"pro","error":{"code":-32700,"message":"Parse error"}}')
            return
        self.heard.append((time.monotonic(), method, params))
        if self.silent:
            return
        # Decided: "register": false is the search and counts as a read, also for 1.39.1: nobody knows the firmware before it.
        search = method == "registration" and params.get("register") is False
        read = method in _WIZ_READS or search
        if not read and self.firmware == "1.39.1":
            self.wrong.append(f"{method} to firmware 1.39.1, which can hang until its power is cut")
        if everybody and not read:
            self.wrong.append(f"{method} sent to every light in the network")
        signed = {"sigTs", "hmac"} & {*params, *message}
        if signed and not self.key:
            self.wrong.append(f"{method} is signed, but this light has no key")
        if self.key and (signed or not (method.startswith("get") or method == "registration")):
            if "sigTs" not in params:
                self.wrong.append(f"{method} is not signed")
                return refuse(method, -32602, "Invalid params")
            if message.get("hmac") != self._mac(params) or self.now() - params["sigTs"] > 30:
                self.wrong.append(f"{method} has a wrong or too old signature")
                return refuse(method, -32605, "Security error")

        if method in ("setPilot", "setState"):
            try:
                problem = self._set({k: v for k, v in params.items() if k != "sigTs"})
            except (TypeError, AttributeError):
                problem = "values of a wrong kind"
            if problem:
                self.wrong.append(f"{method}: {problem}")
                return refuse(method, -32602, "Invalid params")
            return answer(method, {"success": True})
        if method == "getPilot":
            return answer(method, self.pilot)
        if method == "getSystemConfig":
            return answer(method, {"mac": self.mac, "homeId": 653906, "roomId": 989983, "moduleName": self.module,
                                   "fwVersion": self.firmware, "groupId": 0, "drvConf": [30, 1], "ewf": [255, 0, 255, 255, 0, 0, 0],
                                   "ewfHex": "ff00ffff000000", "ping": 0})
        new = [int(n) for n in self.firmware.split(".")[:2]] > [1, 22]
        if method == "getModelConfig" and new:  # bulb.py L1111-1113: only firmware after 1.22 knows it
            return answer(method, self.model)
        if method == "getUserConfig" and not new:  # tests/fake_bulb.py L716-728; not known to ESP01_SHRGB_03 1.25.0
            return answer(method, {"fadeIn": 450, "fadeOut": 500, "dftDim": 100, "pwmRange": [0, 100],
                                   "whiteRange": [2700, 6500], "extRange": [2700, 6500], "opMode": 0, "po": False})
        if method == "registration":
            if not search:
                self.wrong.append("registration without \"register\": false makes the light keep sending its state")
            return answer(method, {"mac": self.mac, "success": True})
        if not read:
            self.wrong.append(f"{method} is no message for showing colors: it sets up, stores, restarts, or is unknown")
        refuse(method, -32601, "Method not found")

    def _set(self, params):
        """Apply a setPilot message. Returns what is wrong with it if the light refuses it."""
        steps = params.pop("elm", None)
        for name, value in params.items():
            low, high = _WIZ_RANGES.get(name, (0, 0))
            if name == "state":
                good = isinstance(value, bool)
            elif name == "sceneId":
                good = value in _WIZ_SCENES
            else:
                if name not in _WIZ_RANGES:
                    return f"unknown value {name}"
                good = type(value) is int and low <= value <= high
            if not good:
                return f"{name} {value!r} is out of range"
        if not params:
            return "nothing to set"
        if steps is not None:
            rows = steps.get("steps", []) if isinstance(steps, dict) else []
            if params.get("sceneId") != 258 or not self.model.get("swHead") or not 1 <= len(rows) <= 12 or \
                    steps.get("modifier") != 100 or steps.get("support") != 17 or any(len(row) != 13 for row in rows):
                return "color steps that this light can't show"
        color = {"r", "g", "b", "c", "w"} & set(params)
        if color and "RGB" not in self.module:
            return "a color for a light without colors"
        if color or params.get("temp") or params.get("sceneId"):  # each of the three replaces the others (README L463-481)
            for name in ("r", "g", "b", "c", "w", "temp", "speed"):
                self.pilot.pop(name, None)
            self.pilot["sceneId"], self.steps = 0, steps
        low = self.model.get("minDimLevel", 10)  # bulb.py L61-62: 10 if the light doesn't say
        if params.get("dimming", low) < low:
            self.wrong.append(f"dimming {params['dimming']} is below this light's minimum {low}")
            params["dimming"] = low
        self.pilot.update(params)

    def shown(self):
        level = self.pilot.get("dimming", 100) / 100
        if not self.pilot.get("state"):
            return BLACK
        if self.steps:  # the mean over the light: r, g, b, 0, 0, 0, brightness, ..., width in each step
            rows, total = self.steps["steps"], self.model["swHead"]
            return tuple(min(1, sum(row[c] / 255 * row[7] / 100 * row[12] for row in rows) / total) * level for c in (1, 2, 3))
        colors = [self.pilot.get(name, 0) / 255 for name in "rgbcw"]
        if self.pilot.get("sceneId") or self.pilot.get("temp") or not {"r", "g", "b", "c", "w"} & set(self.pilot):
            return _light((1, 1, 1), 0, level)
        return _light(colors[:3], colors[3] + colors[4], level)


# ----------------------------------------------------------------------------------------------------------- Magic Home

# Model number -> "first version:kind", newest first. flux_led models_db.py L658-1370.
# 8 and 9 are the length of a color message; a: turns on with a color; d: also effects with a brightness.
_MAGIC = {0x01: "0:old", 0x02: "0:old", 0x03: "0:oldcct", 0x04: "6:8a 0:8", 0x06: "2:8d 1:8a 0:8", 0x07: "2:9d 0:9",
          0x08: "2:8d 1:8a 0:8", 0x09: "0:cct", 0x0E: "9:9d 7:9a 0:9", 0x1E: "9:9d 7:9a 0:9", 0x10: "0:xmas", 0x1A: "0:xmas",
          0x1C: "0:cctw", 0x1D: "0:8a", 0x21: "2:8a 0:8", 0x41: "2:8a 0:8", 0x25: "0:9", 0x33: "9:8d 6:8a 0:8",
          0x35: "10:25 9:9d 7:9a 0:9", 0x44: "9:8a 0:8", 0xA1: "0:a1", 0xA2: "0:a2", 0xB6: "0:25",
          **dict.fromkeys((0xA3, 0xA4, 0xA6, 0xA7), "0:a3"), **dict.fromkeys((0x19, 0x93, 0x94, 0x95, 0x96, 0x97), "0:plug")}
_MAGIC_ALL = {0x04, 0x08, 0x16, 0x17, 0x1D, 0x21, 0x25, 0x33, 0x52, 0x62, 0x81, 0xE1, 0xE2}  # always_writes_white_and_colors
_MAGIC_MODES = {0x06, 0x07, 0x0E, 0x1E, 0x35}  # RGB&W or RGB/W by their setting: both masks are right
_MAGIC_WHITES = {0x03, 0x16, 0x52, 0x62, 0xE1, 0xE2}  # red is warm white and green is cold white (channel_map, L690-1371)
_MAGIC_SIZES = {0x81: 4, 0x71: 4, 0x61: 5, 0x38: 5, 0x42: 5, 0x47: 3, 0x35: 9, 0x3B: 13, 0x37: 4, 0x73: 5, 0x51: 70,  # with checksum
                0x11: 5, 0x22: 5, 0x32: 5, 0x63: 5, 0x72: 3, 0x2B: 4,  # questions
                0x10: 12, 0x21: 88, 0x62: 5, 0x2A: 16, 0xE0: 14}
_MAGIC_SETUP = {0x10: "sets the clock", 0x21: "sets timers", 0x62: "sets the kind of strip and the order of colors", 0x2A: "sets remotes"}
_MAGIC_HEAD = bytes.fromhex("b0b1b2b30001")


class MagicHome(_Network):
    """A Magic Home (LEDENET) controller. Facts from flux_led: protocol.py L207-275 (answers), L762-782 (wrapped messages),
    L857-998 (first generation), L999-1431 (8 and 9 byte colors, effects), L1433-1612 (HSV), L1684-2380 (0xA1 to 0xA7),
    L2461-2700 (white, Christmas); models_db.py L658-1370; scanner.py L68-171 (search); mockdevice.py L66-156.

    state["red"] and so on are the bytes as sent. `stored`: colors whose first byte 31 is "persistence true" (L1084, L1365).
    Decided: a light that a color doesn't turn on takes the color and stays dark. A message in another model's form is ignored.
    """

    def __init__(self, address, broadcast, model=0x33, version=9, state=None):
        super().__init__(address, broadcast, 48899)
        self.model, self.version, self.stored, self._address = model, version, [], address
        kind = next(k for first, k in (part.split(":") for part in _MAGIC.get(model, "0:8").split()) if version >= int(first))
        self.turns_on = kind in ("8a", "8d", "9a", "9d", "a1", "a2", "a3", "cctw", "xmas")  # requires_turn_on, L431-2636
        self.dimmed_effects = kind in ("8d", "9d")
        self.kind = {"8a": "8", "8d": "8", "9a": "9", "9d": "9"}.get(kind, kind)
        self.wraps = self.kind in ("25", "a3", "cctw", "xmas")
        self.state = {"power": True, "pattern": 0x61, "mode": 0x01, "speed": 0x10, "red": 0, "green": 0, "blue": 0,
                      "warm": 0, "cold": 0, "color_mode": 0xF0 if self.kind != "old" else 0, "level": 100, **(state or {})}
        self._listener = self._socket(socket.SOCK_STREAM, address, 5577)
        self._listener.listen(5)
        self._start()

    def _datagram(self, data, send, everybody):  # scanner.py L88-136, L162-171
        self.heard.append((time.monotonic(), data))
        if data == b"HF-A11ASSISTHREAD":
            answer = f"{self._address},{'B4E842' + socket.inet_aton(self._address)[1:].hex().upper()},AK001-ZJ2145"
        elif data == b"AT+LVER\r":
            answer = f"+ok={self.model:02X}_{self.version:02d}_20210428_ZG-BL\r"
        else:
            self.wrong.append(f"{data!r} is no search: it reads or sets the Wi-Fi module")
            return
        if not self.silent:
            send(answer.encode())

    def _size(self, buffer):
        """Length of the message at the start of the buffer, 0 if it isn't known yet, None for an unknown first byte."""
        first, kind = buffer[0], self.kind
        if first == 0xB0:
            return 11 + int.from_bytes(buffer[8:10], "big") if len(buffer) >= 10 else 0
        if first == 0x59 or first == 0xA0:
            return int.from_bytes(buffer[1:3], "big") if first == 0x59 and len(buffer) >= 3 else 0
        if first in (0xCC, 0xEF):
            return 3
        if kind.startswith("old"):
            return {0x56: 4 if kind == "oldcct" else 5, 0xBB: 4, 0x81: 4}.get(first)
        if first in (0x31, 0x41):
            # Power after a power cut: 31, four states of F0, 0F or FF, F0 and the checksum: 7 bytes (protocol.py L670-690).
            if len(buffer) == 7 and buffer[5] == 0xF0 and set(buffer[1:5]) <= {0xF0, 0x0F, 0xFF} and sum(buffer[:6]) & 255 == buffer[6]:
                return 7
            return 13 if kind == "a2" and first == 0x41 or kind == "a3" else 8 if kind == "8" else 9
        special = {("a1", 0x61): 6, ("a1", 0x62): 13, ("a1", 0x63): 4, ("a2", 0x62): 11, ("a2", 0x73): 13, ("a3", 0x62): 11,
                   ("a3", 0x73): 13, ("xmas", 0x38): 4}
        return special.get((kind, first)) or (4 if first == 0x62 and self.model == 0x25 else _MAGIC_SIZES.get(first))

    def _stream(self, s, buffer):
        while buffer:
            size = self._size(buffer)
            if size is None:
                self.heard.append((time.monotonic(), bytes(buffer)))
                self.wrong.append(f"no message of this model: {buffer.hex(' ')}")
                buffer.clear()
            if not size or len(buffer) < size:
                return
            message = bytes(buffer[:size])
            self.heard.append((time.monotonic(), message))
            if self.silent:
                del buffer[:size]
                continue
            inner = message
            if message[0] == 0xB0:
                inner = message[10:-1]
                if message[:6] != _MAGIC_HEAD or message[6] not in (1, 2) or sum(message[:-1]) & 255 != message[-1] or \
                        not inner or not self.wraps:
                    self.wrong.append(f"wrapped message with a wrong header or checksum, or not for this model: {message.hex(' ')}")
                    return buffer.clear()
            answer, problem = self._message(inner, message[0] == 0xB0)
            if problem:
                self.wrong.append(f"{problem}: {message.hex(' ')}")
                if "checksum" in problem:  # the start of the next message isn't known
                    return buffer.clear()
            del buffer[:size]
            if answer:
                if message[0] == 0xB0:  # asked in a frame, answered in a frame (mockdevice.py L128-156)
                    answer = _MAGIC_HEAD + bytes((1, message[7])) + len(answer).to_bytes(2, "big") + answer
                    answer += bytes((sum(answer) & 255,))
                s.sendall(answer)

    def _message(self, m, wrapped):
        """Apply one message without its frame. Returns (answer, what is wrong)."""
        first, kind, state = m[0], self.kind, self.state
        if first == 0xEF or kind.startswith("old") and first == 0x81:  # questions of the other generation stay without an answer
            if kind.startswith("old") and m == b"\xef\x01\x77":
                s = state
                return bytes((0x66, self.model, 0x23 if s["power"] else 0x24, s["pattern"], s["mode"], s["speed"], s["red"], s["green"],
                              s["blue"], s["warm"], 0x99)), None  # L207-236
            return None, None if m in (b"\xef\x01\x77", b"\x81\x8a\x8b\x96") else "malformed question"
        if kind.startswith("old"):  # no checksums, fixed last bytes (L857-998)
            if first == 0xCC and m[1] in (0x23, 0x24) and m[2] == 0x33:
                state["power"] = m[1] == 0x23
            elif first == 0xBB and 0x25 <= m[1] <= 0x4C and 1 <= m[2] <= 31 and m[3] == 0x44:
                state.update(pattern=m[1], speed=m[2])
            elif first == 0x56 and m[-1] == 0xAA:
                state.update(zip(("red", "green", "blue"), m[1:-1]), pattern=0x61)
            else:
                return None, "malformed or out of range"
            return None, None
        if first == 0xCC:
            return None, "power message of the first generation"
        # Without a checksum of their own: E0 (L1610), the strip question of 0xA1 and, in the recorded messages, 38 for Christmas (L2643)
        bare = first == 0xE0 or m == b"\x63\x12\x21\x36" or kind == "xmas" and first == 0x38 and m[-1] == 0
        if not bare and sum(m[:-1]) & 255 != m[-1]:
            return None, "wrong checksum or length"
        if wrapped and first not in (0x59, 0xA0) and len(m) != self._size(m):
            return None, "wrong length"
        if not wrapped and self.wraps and not (first == 0x81 or kind == "25" and first != 0xE0):
            return None, "this model wants its messages wrapped"
        if first == 0x81 and m == b"\x81\x8a\x8b\x96":
            return self._answer(), None
        if first == 0x71 and m[1] in (0x23, 0x24) and m[2] == 0x0F:
            state["power"] = m[1] == 0x23
            return bytes((0x0F, 0x71, m[1], 0x80 + m[1] & 255)), None  # the only answer to a setting
        if m in (b"\x63\x12\x21\x0f\xa5", b"\x63\x12\x21\x36"):  # 50 pixels: L1757, L2145
            strip = {"a1": "63003205000000000000029c", "a2": "00630032000104033201d0", "a3": "00630032000104033201d0"}
            return bytes.fromhex(strip.get(kind, "")), None
        if m[:-1] in (b"\x11\x1a\x1b\x0f", b"\x22\x2a\x2b\x0f", b"\x32\x3a\x3b\x0f", b"\x72\x00", b"\x2b\x2c\x2d"):
            return None, None  # questions about clock, timers, power cut, music and remotes: not simulated
        if first == 0x31 and len(m) == 7:
            return None, "sets the power after a power cut"
        if first in _MAGIC_SETUP:
            return None, _MAGIC_SETUP[first]
        if kind == "plug":
            return None, "a color or effect for a plug"
        good, wrong = self._effect(m) if first in (0x61, 0x38, 0x42, 0x51, 0x73, 0x37) else self._color(m)
        if good is None:
            return None, wrong or "malformed, out of range or not for this model"
        state.update(good, power=state["power"] or self.turns_on)
        if first == 0x31:
            self.stored.append(m)
        return None, wrong

    def _effect(self, m):
        first, kind, note = m[0], self.kind, None
        if first == 0x61 and kind == "a1" and m[4] == 0x0F:  # L1735-1742: number + 99
            number = int.from_bytes(m[1:3], "big") - 99
            return ({"pattern": 0x60, "effect": number, "speed": m[3]} if 1 <= number <= 300 and m[3] <= 100 else None), None
        if first == 0x61 and m[3] == 0x0F and kind in ("8", "9", "25", "cct", "cctw"):
            note = "effect without brightness: flux_led sends 38 to this model" if self.dimmed_effects else None
            return ({"pattern": m[1], "speed": m[2], "level": 100} if m[1] in {*range(0x25, 0x3B), 0x3C, 0x4A, 0x4C} and
                    1 <= m[2] <= 31 else None), note
        if first == 0x38 and (self.dimmed_effects and 0x24 <= m[1] <= 0x3A and 1 <= m[3] <= 100 or kind == "xmas" and
                              1 <= m[1] <= 100) and 1 <= m[2] <= 31:
            return {"pattern": m[1], "speed": m[2], "level": m[3] if kind != "xmas" else 100}, None
        if first == 0x42 and kind in ("a2", "a3") and m[1] and m[2] <= 100 and 1 <= m[3] <= 100:
            return {"pattern": 0x60, "effect": m[1], "speed": m[2], "level": m[3]}, None
        if first == 0x51 and kind in ("8", "9", "25") and m[64] == 0 and 1 <= m[65] <= 31 and m[66] in (0x3A, 0x3B, 0x3C) and \
                m[67:69] == b"\xff\x0f":  # 16 times 51 or 00 and a color (L721-746)
            return {"pattern": 0x60, "speed": m[65], "level": 100}, None
        if first == 0x73 and m[1] in (0, 1) or first == 0x37 and m[1] <= 3 and m[2] == 0:
            return {"pattern": 0x62, "level": 100}, None  # by the microphone
        return None, None

    def _color(self, m):
        first, kind = m[0], self.kind
        static = {"pattern": 0x61, "level": 100}
        if first in (0x31, 0x41) and kind in ("8", "9", "25", "a1") and m[-2] == 0x0F:  # L1073-1114, L1353-1384
            whites, mask = (m[4:5] + b"\0" if len(m) == 8 else m[4:6]), m[-3]
            if mask not in (0x00, 0xF0, 0x0F):
                return None, "the byte that chooses colors or whites is neither 00, F0 nor 0F"
            if kind == "25":
                return None, "version 10 of this model wants hue and saturation (E0)"
            note = None
            if self.model not in _MAGIC_MODES and (mask == 0) != (self.model in _MAGIC_ALL):  # base_device.py L1169-1175
                note = f"flux_led never sends {mask:02x} as the choice of colors or whites to this model"
            new = dict(zip(("red", "green", "blue"), m[1:4] if mask != 0x0F else bytes(3)))
            new.update(zip(("warm", "cold"), whites if mask != 0xF0 else bytes(2)))
            return {**static, **new, "color_mode": mask}, note
        if first == 0x41 and kind in ("a2", "a3") and 1 <= m[1]:  # L1888-1920, L2300-2330: one color is preset 1
            return {**static, "red": m[2], "green": m[3], "blue": m[4], "warm": 0, "color_mode": 0xF0}, None
        if first == 0x47 and kind in ("a2", "a3"):
            return {**static, "warm": m[1], "color_mode": 0x0F}, None
        if first == 0x35 and kind in ("cct", "cctw") and m[1] == 0xB1 and m[2] <= 100 and m[3] <= 100 and m[7] == 3:  # L2497-2527
            return self._whites(m[2], m[3]), None
        if first == 0xE0 and m[1:3] == b"\x01\x00" and m[9:] == b"\0\0\x14\0\0" and kind == "25":  # L1550-1612
            if m[3] == 0xA1 and m[4] <= 180 and m[5] <= 100 and m[6] <= 100:
                return self._hue(*m[4:7]), None
            if m[3] == 0xB1 and m[7] <= 100 and m[8] <= 100:
                return self._whites(m[7], m[8]), None
        if first == 0x3B and kind == "xmas" and m[1] == 0xA1 and m[2] <= 180 and m[3] <= 100 and m[4] <= 100:  # L2660-2700
            return self._hue(*m[2:5]), None
        if first in (0x59, 0xA0) and (kind == "a3" and first == 0x59 or kind == "xmas" and first == 0xA0):  # L2360-2400
            if first == 0x59 and int.from_bytes(m[1:3], "big") == len(m) and m[-6:-4] == b"\0\x1e" and 1 <= m[-4] <= 5 and m[-3] <= 100:
                colors = [m[i:i + 3] for i in range(3, len(m) - 6, 3)]
            elif first == 0xA0 and len(m) == 4 + 8 * m[2]:
                colors = [m[i + 2:i + 5] for i in range(3, len(m) - 1, 8)]
            else:
                return None, None
            mean = [round(sum(c[i] for c in colors) / len(colors)) for i in range(3)]
            return {**static, **dict(zip(("red", "green", "blue"), mean)), "warm": 0, "zones": colors, "color_mode": 0xF0}, None
        return None, None

    @staticmethod
    def _hue(half, saturation, value):
        rgb = [round(c * 255) for c in colorsys.hsv_to_rgb(half / 180, saturation / 100, value / 100)]
        return {"pattern": 0x61, "level": 100, "hsv": (half, saturation, value), "red": rgb[0], "green": rgb[1], "blue": rgb[2],
                "warm": 0, "cold": 0, "color_mode": 0xF0}

    @staticmethod
    def _whites(cold, level):
        return {"pattern": 0x61, "level": 100, "red": 0, "green": 0, "blue": 0, "warm": round(255 * level * (100 - cold) / 10000),
                "cold": round(255 * level * cold / 10000), "color_mode": 0x0F}

    def _answer(self):  # L240-275; 0xB6 only has the long form (L1455-1500, 27 bytes)
        s, power = self.state, 0x23 if self.state["power"] else 0x24
        if self.model == 0xB6:
            h, sat, value = colorsys.rgb_to_hsv(s["red"] / 255, s["green"] / 255, s["blue"] / 255)
            white = s["warm"] + s["cold"]
            answer = bytes((0xEA, 0x81, 1, 0, self.model, self.version, power, s["pattern"], 0, s["speed"], s["color_mode"], round(h * 180),
                            round(sat * 100), round(value * 100), round(100 * s["cold"] / white) if white else 0,
                            min(100, round(white / 2.55)))) + bytes(10)
        else:
            answer = bytes((0x81, self.model, power, s["pattern"], s["mode"], s["speed"], s["red"], s["green"], s["blue"], s["warm"],
                            self.version, s["cold"], s["color_mode"]))
        return answer + bytes((sum(answer) & 255,))

    def shown(self):
        s = self.state
        if not s["power"]:
            return BLACK
        if s["pattern"] not in (0x61, 0x41):
            return _light((1, 1, 1), 0, s["level"] / 100)
        red, green, blue, white = s["red"] / 255, s["green"] / 255, s["blue"] / 255, (s["warm"] + s["cold"]) / 255
        return _light(BLACK, white + red + green) if self.model in _MAGIC_WHITES else _light((red, green, blue), white)


# --------------------------------------------------------------------------------------------------------- Bluetooth links

class _Link:
    """The two ends of a GATT link: send() writes to the light, receive() gives what it notifies."""

    def __init__(self):
        self.heard, self.wrong, self.closed, self._answers = [], [], False, queue.Queue()

    def send(self, data, sure=True):
        if self.closed:  # a test that connects again sets closed to False
            raise ConnectionError("the link is closed")
        self.heard.append((time.monotonic(), bytes(data)))
        problem = self._message(bytes(data), sure)
        if problem:
            self.wrong.append(f"{problem}: {bytes(data).hex(' ')}")

    def receive(self, timeout):
        try:
            return self._answers.get(timeout=timeout)
        except queue.Empty:
            return None

    def close(self):
        self.closed = True


# Model number -> light types, first the one that UniLED lists first (banlanx_6xx.py L676-808).
_SP_TYPES = {0x1F: (0x81, 0x83, 0x85, 0x87, 0x8A, 0x82, 0x84, 0x8D, 0x86, 0x88, 0x8B, 0x8E, 0x89, 0x8C),
             0x20: (0x01,), 0x21: (0x03,), 0x22: (0x05,), 0x23: (0x07,), 0x24: (0x0A,), 0x25: (0x02,), 0x26: (0x04, 0x0D), 0x27: (0x06,),
             0x28: (0x08,), 0x29: (0x0B, 0x0E), 0x2C: (0x01,), 0x2D: (0x03,), 0x2E: (0x05,), 0x2F: (0x07,), 0x30: (0x0A,), 0x31: (0x02,),
             0x32: (0x04, 0x0D), 0x33: (0x06,), 0x34: (0x08,), 0x35: (0x0B, 0x0E)}
# Lower 7 bits of the type (L475-672): colors (P by PWM, S by data line), whites (the same), two kinds of white
_SP_KINDS = {0x01: ("", "P", 0), 0x03: ("", "P", 1), 0x05: ("P", "", 0), 0x07: ("P", "P", 0), 0x0A: ("P", "P", 1), 0x02: ("", "S", 0),
             0x04: ("", "S", 1), 0x0D: ("", "S", 1), 0x06: ("S", "", 0), 0x08: ("S", "S", 0), 0x0B: ("S", "S", 1), 0x0E: ("S", "S", 1),
             0x09: ("S", "P", 0), 0x0C: ("S", "P", 1)}
_SP_EFFECTS = {"P": {3: (1, 0x0C), 5: (0, 2), 7: (1, 3), 4: (1, 3), 6: (1, 1)},  # L172-436: mode -> first and last effect
               "S": {3: (1, 0x92), 5: (1, 0x12), 7: (1, 0x12), 4: (1, 0x0A), 6: (1, 5)}}
_SP_SETUP = {0x08: "sets the effect for on and off", 0x0A: "sets whether color and white shine together",
             0x0B: "sets the power after a power cut", 0x6A: "sets the type of light", 0x6B: "sets the order of colors"}
_SP_SIMPLE = {0x54: ("speed", 1, 10), 0x55: ("length", 1, 150), 0x56: ("direction", 0, 1), 0x58: ("loop", 0, 1),  # L1380-1450
              0x59: ("input", 0, 2), 0x5A: ("gain", 1, 16), 0x5D: ("play", 0, 1)}


class Sp6xx(_Link):
    """A BanlanX SP630E to SP64xE controller. UniLED banlanx_6xx.py: frame L897-930, answer L935-1077, messages L1142-1450,
    models L676-808, types L475-672; writes only with response: device.py L499-502.

    The answer has the 53 bytes that UniLED reads, its offsets counted from the start of the frame. Decided: nothing but the
    question gets an answer; no other message turns the light on; a static color (52) in another mode is kept but not shown.
    """

    def __init__(self, model=0x22, type=None, state=None):
        super().__init__()
        self.model, self.type = model, _SP_TYPES[model][0] if type is None else type
        if type is not None and type not in _SP_TYPES[model]:  # UniLED has no settings for it (L1524-1531); still answers
            self.colors, self.whites, self.two = _SP_KINDS.get(type & 0x7F, ("P", "", 0))
        else:
            self.colors, self.whites, self.two = _SP_KINDS[self.type & 0x7F]
        self.modes = ({1: (1, 1)} if self.colors else {}) | ({2: (1, 1)} if self.whites else {})
        self.modes |= {m: _SP_EFFECTS[self.colors][m] for m in (3, 5, 7) if self.colors}
        self.modes |= {m: _SP_EFFECTS[self.whites][m] for m in (4, 6) if self.whites}
        self.state = {"onoff_effect": 1, "onoff_speed": 1, "onoff_pixels": 1, "coexistence": 0, "on_power": 0, "power": True, "loop": 0,
                      "order": 0, "mode": 1 if self.colors else 2, "effect": 1, "play": 1, "color_level": 255, "white_level": 255,
                      "rgb": (255, 255, 255), "cold": 255, "warm": 255, "speed": 5, "length": 50, "direction": 0, "gain": 8, "input": 0,
                      "dynamic_rgb": (255, 255, 255), "dynamic_cold": 255, "dynamic_warm": 255, "diy": 0, **(state or {})}

    def _answer(self):
        s, a = self.state, bytearray(53)
        a[:6] = 0x53, 0x02, 0, 1, 0, 47
        a[11:18] = b"V1.0.00"
        a[19:22] = self.type, s["onoff_effect"], s["onoff_speed"]
        a[22:24] = s["onoff_pixels"].to_bytes(2, "big")
        a[24:26] = s["coexistence"], s["on_power"]
        a[29:37] = s["power"], s["loop"], s["order"], s["mode"], s["effect"], s["play"], s["color_level"], s["white_level"]
        a[37:42] = *s["rgb"], s["cold"], s["warm"]
        a[42:47] = s["speed"], s["length"], s["direction"], s["gain"], s["input"]
        a[47:53] = *s["dynamic_rgb"], s["dynamic_cold"], s["dynamic_warm"], s["diy"]
        return bytes(a)

    def _message(self, m, sure):
        s, note = self.state, None if sure else "written without response"
        if len(m) < 6 or m[0] != 0x53 or m[2:5] != b"\0\1\0" or len(m) != 6 + m[5]:
            return "not a whole frame 53, command, 00 01 00, length, data"
        command, data = m[1], m[6:]
        size = {0x02: 1, 0x50: 1, 0x51: 2, 0x52: 4, 0x53: 2, 0x57: 3, 0x60: 2, 0x61: 2}.get(command, 1)
        if command in _SP_SETUP:
            return _SP_SETUP[command]
        if len(data) != size:
            return "wrong number of bytes for this command, or an unknown command"
        if command == 0x02 and data[0] == 1:
            self._answers.put(self._answer())
        elif command == 0x50 and data[0] <= 1:
            s["power"] = data[0] == 1
        elif command == 0x51 and data[0] <= 1 and (self.whites if data[0] else self.colors):
            s["white_level" if data[0] else "color_level"] = data[1]
        elif command == 0x52 and self.colors:
            s.update(rgb=tuple(data[:3]), color_level=data[3])
            if s["mode"] not in (1, 2):
                note = "a static color in a mode that isn't static: UniLED sends 57 then"
        elif command == 0x57 and self.colors:
            s["dynamic_rgb"] = tuple(data)
            if s["mode"] in (1, 2):
                note = "the color of an effect in a static mode: UniLED sends 52 then"
        elif command == 0x53 and data[0] in self.modes and self.modes[data[0]][0] <= data[1] <= self.modes[data[0]][1]:
            s.update(mode=data[0], effect=data[1])
        elif command in (0x60, 0x61) and self.two:
            s.update(zip(("cold", "warm") if command == 0x61 else ("dynamic_cold", "dynamic_warm"), data))
        elif command in _SP_SIMPLE and _SP_SIMPLE[command][1] <= data[0] <= _SP_SIMPLE[command][2]:
            s[_SP_SIMPLE[command][0]] = data[0]
        else:
            return "out of range, unknown, or not for this type of light"
        return note

    def shown(self):
        s = self.state
        if not s["power"]:
            return BLACK
        white = s["white_level"] / 255 * (min(1, (s["cold"] + s["warm"]) / 255) if self.two else 1)
        if s["mode"] == 1:
            level = s["color_level"] / 255
            return _light([c / 255 * level for c in s["rgb"]], white if self.whites and s["coexistence"] else 0)
        if s["mode"] == 2:
            return _light(BLACK, white)
        return _light((1, 1, 1), 0, s["white_level" if s["mode"] in (4, 6) else "color_level"] / 255)


# elkbledom models.json (MIT), in its order: name, handle, characteristics to write and to be notified, kinds of effects, highest speed,
# then the messages. "_" stands for a space in a name. Two characters are one byte, or a value: r. g. b. color, i. brightness 0-100,
# v. effect or speed, w. c. warm and cold white, h. m. s. d. time and day. BB in the last but two are placeholders the source left.
_ELK_MODELS = """
ELK-BTC - fff3 fff4 EFFECTS 255 on=7E0004F00001FF00EF off=7E0004000000FF00EF white=7E0001i.00000000EF speed=7E0002v.00000000EF
  effect=7E0003v.03FFFF00EF temp=7E000502w.c.0000EF color=7E000503r.g.b.0AEF level=7E0001i.00000000EF query=7E0001FA00000000EF
ELK-BTCW - fff3 fff4 EFFECTS 255 on=7E0004F00001FF00EF off=7E0004000000FF00EF white=7E0001i.00000000EF temp=7E000502w.c.0000EF
  level=7E0001i.00000000EF query=7E0001FA00000000EF
ELK-BLEDOB - fff3 fff4 EFFECTS 183 on=7E0704FF00010201EF off=7E07040000000201EF white=7E0701i.00000000EF speed=7E0702v.00000000EF
  effect=7E0703v.03FFFF00EF temp=7E070502w.c.0000EF color=7E070503r.g.b.0AEF level=7E0401i.01FF0201EF query=7E0001FA00000000EF
ELK-BLEDDM - fff3 fff4 EFFECTS 100 on=7E0404F00001FF00EF off=7E0404000000FF00EF white=7E0001i.00000000EF speed=7E0402v.FFFFFF00EF
  effect=7E0503v.03FFFF00EF temp=7E000502w.c.0000EF color=7E000503r.g.b.00EF level=7E0401i.FF00FF00EF query=7E0001FA00000000EF
ELK-BLEDOM0E - fff3 fff4 EFFECTS 255 on=7E0704FF00010201EF off=7E07040000000201EF white=7E0701i.00000000EF speed=7E0702v.00000000EF
  effect=7E0703v.03FFFF00EF temp=7E070502w.c.0000EF color=7E070503r.g.b.0AEF level=7E0401i.01FF0201EF query=7E0001FA00000000EF
ELK-BLEDOM 13 fff3 fff4 EFFECTS 255 on=7E0404F00001FF00EF off=7E0404000000FF00EF white=7E0701i.00000000EF speed=7E0702v.00000000EF
  effect=7E0703v.03FFFF00EF temp=7E070502w.c.0000EF color=7E070503r.g.b.0AEF level=7E0401i.01FF0201EF query=7E0001FA00000000EF
ELK-BLEDOM - fff3 fff4 EFFECTS 255 on=7E0004F00001FF00EF off=7E0004000000FF00EF white=7E0001i.00000000EF speed=7E0002v.00000000EF
  effect=7E0003v.03000000EF temp=7E000502w.c.0000EF color=7E000503r.g.b.00EF level=7E0001i.FF00FF00EF query=7E0001FA00000000EF
ELK-BLE - fff3 fff4 EFFECTS 255 on=7E0004F00001FF00EF off=7E0004000000FF00EF white=7E0001i.00000000EF speed=7E0002v.00000000EF
  effect=7E0003v.03000000EF temp=7E000502w.c.0000EF color=7E000503r.g.b.00EF level=7E0401i.FF00FF00EF query=7E0001FA00000000EF
LEDBLE - ffe1 ffe2 EFFECTS 255 on=7E00040100000000EF off=7E0004000000FF00EF white=7E0001i.00000000EF speed=7E0002v.00000000EF
  effect=7E0003v.03000000EF temp=7E000502w.c.0000EF color=7E000503r.g.b.00EF level=7E0001i.00000000EF query=7E0010
LEDBLE- 14 ffe1 ffe1 EFFECTS_LEDLAMP 100 on=7EFF0401FFFFFFFFEF off=7EFF0400FFFFFFFFEF level=7EFF01i.00FFFFFFEF speed=7EFF02v.00FFFFFFEF
  effect=7EFF03v.03FFFFFFEF color=7EFF0503r.g.b.FFEF
LEDBLE-02 - ffe1 ffe2 EFFECTS 255 on=7E00040100000000EF off=7E0004000000FF00EF white=7E0001i.00000000EF speed=7E0002v.00000000EF
  effect=7E0003v.03000000EF temp=7E000502w.c.0000EF color=7E000503r.g.b.00EF level=7E0001i.00000000EF query=7E0010
  motor_power=7EFF04v.02FFFFFFEF motor_mode=7E0115v.FFFFFFFFEF motor_speed=7E0116v.FFFFFFFFEF
LED- - ffe1 ffe1 EFFECTS 255 on=7E040401FFFFFF00EF off=7E04040000000000EF white=7E0401i.FFFFFF00EF speed=7E0002v.00000000EF
  effect=7E0503v.03FFFF00EF temp=7E000502w.c.0000EF color=7E070503r.b.g.00EF level=7E0401i.FFFFFF00EF
JACKYLED - ffe1 ffe1 EFFECTS 255 on=7E040401FFFFFF00EF off=7E04040000000000EF white=7E0401i.FFFFFF00EF speed=7E0002v.00000000EF
  effect=7E0503v.03FFFF00EF temp=7E000502w.c.0000EF color=7E070503r.b.g.00EF level=7E0401i.FFFFFF00EF
XROCKER - ffe1 ffe1 EFFECTS 255 on=7BFF0401FFFFFFFFBF off=7BFF0400FFFFFFFFBF white=7BFF01i.FFFFFFFFBF speed=7BFF02v.FFFFFFFFBF
  effect=7BFF03v.03FFFFFFBF temp=7BFF0502w.c.FFFFBF color=7BFF0503r.g.b.FFBF level=7B0401i.FFFFFFFFBF query=7E10
MELK-OG10 - fff3 fff4 EFFECTS_MELK_Ox 255 on=7E0704FF00010201EF off=7E07040000000200EF white=7E070501i.FF0201 speed=7E0402v.FFFFFF00EF
  effect=7E0503v.06FFFF00EF temp=7E060502w.c.FF08EF color=7E000503r.g.b.00EF level=7E0401i.FF00FF00EF query=7E040100FF00FF00EF
  hello0=7E0783 hello1=7E0404
MELK-OF10 - fff3 fff4 EFFECTS_MELK_Ox 255 on=7E0404F00001FF00EF off=7E0404000000FF00EF white=7E070501i.FF0201 speed=7E0402v.FFFFFF00EF
  effect=7E0503v.06FFFF00EF temp=7E060502w.c.FF08EF color=7E000503r.g.b.00EF level=7E0401i.01FFFF00EF query=7E0001FA00000000EF
  hello0=7E0783 hello1=7E0404
MELK-OF21 - fff3 fff4 EFFECTS_MELK_Ox 255 on=7E0704FF00010201EF off=7E07040000000201EF color=7E070503r.g.b.10EF level=7E0401i.01FF0201EF
  effect=7E0703v.06FFFF00EF hello0=7E0683h.m.s.d.00EF hello1=7E0737FFFFFF00FFEF
MELK-OC10 - fff3 fff4 EFFECTS_MELK_Ox 255 on=7E0404F00001FF00EF off=7E0404000000FF00EF white=7E070501i.FF0201 speed=7E0402v.FFFFFF00EF
  effect=7E0503v.06FFFF00EF temp=7E060502w.c.FF08EF color=7E000503r.g.b.00EF level=7E0401i.01FFFF00EF query=7E0001FA00000000EF
  hello0=7E0783 hello1=7E0404
MELK-OA10 - fff3 fff4 EFFECTS_MELK_Ox 255 on=7E0404F00001FF00EF off=7E0404000000FF00EF white=7E070501i.FF0201 speed=7E0402v.FFFFFF00EF
  effect=7E0503v.06FFFF00EF temp=7E060502w.c.FF08EF color=7E000503r.g.b.00EF level=7E0401i.01FFFF00EF query=7E0001FA00000000EF
  hello0=7E0783 hello1=7E0404
MELK-OA21 - fff3 fff4 EFFECTS_STRIPX 255 on=7E0404F00001FF00EF off=7E0404000000FF00EF speed=7E0402v.FFFFFF00EF effect=7E0503v.06FFFF00EF
  color=7E000503r.g.b.00EF level=7E0401i.01FFFF00EF hello0=7E0783 hello1=7E0404
MELK - fff3 fff4 EFFECTS_MELK 255 on=7E00040100000000EF off=7E0004000000FF00EF white=7E070501i.FF0201 speed=7E0402v.FFFFFF00EF
  effect=7E0503v.06FFFF00EF temp=7E060502w.c.FF08EF color=7E000503r.g.b.00EF level=7E0401i.FF00FF00EF query=7E0001FA00000000EF
  hello0=7E0783 hello1=7E0404
ELK-BULB2 - fff3 fff4 EFFECTS 255 on=7E0004F00001FF00EF off=7E00040100000000EF white=7E0001i.00000000EF speed=7E0002v.00000000EF
  effect=7E0003v.03000000EF temp=7E000502w.c.0000EF color=7E000503r.g.b.00EF level=7E0401i.FF00FF00EF query=7E0001FA00000000EF
ELK-BULB - fff3 fff4 EFFECTS 255 on=7E00040100000000EF off=7E0004000000FF00EF white=7E0001i.00000000EF speed=7E0002v.00000000EF
  effect=7E0003v.03000000EF temp=7E000502w.c.0000EF color=7E000503r.g.b.00EF level=7E0401i.FF00FF00EF query=7E0001FA00000000EF
ELK-LAMPL - fff3 fff4 EFFECTS 255 on=7E00040100000000EF off=7E0004000000FF00EF white=7E0001i.00000000EF speed=7E0002v.00000000EF
  effect=7E0003v.0300000000EF temp=7E000502w.c.0000EF color=7E000503r.g.b.00EF level=7E0401i.FF00FF00EF query=7E0001FA00000000EF
XSL- - fff3 fff4 EFFECTS 255 on=7E0404010001FF00EF off=7E0404000000FF00EF white=7E0001BB00000000EF speed=7E0402BBFFFFFF00EF
  effect=7E0503BB03FFFF00EF temp=7E060502BBBBFF08EF
LED_LIGHT_STRIP - fff3 fff4 EFFECTS 255 on=7E0404010001FF00EF off=7E0404000000FF00EF white=7E0001BB00000000EF speed=7E0402BBFFFFFF00EF
  effect=7E0503BB03FFFF00EF temp=7E060502BBBBFF08EF
DMRRBA-007 - 0002 0003 EFFECTS_DMRRBA 255 on=5A010201 off=5A010200 white=5A0601i.00 speed=5A0404v. effect=5A0401v. temp=5A0601w.c.
  color=5A0701r.g.b. level=5A0301i.00
"""
_ELK_EFFECTS = {"EFFECTS": range(135, 157), "EFFECTS_LEDLAMP": range(135, 157), "EFFECTS_STRIPX": range(1, 221),  # definitions.json
                "EFFECTS_DMRRBA": range(1, 10), "EFFECTS_MELK_Ox": (*range(6), 16, 32, 48, 64, 128, 144, 207),
                "EFFECTS_MELK": (0, 1, 5, 10, 16, 22, 26, 28, 33, 58, 75, 77, 151, 152, 155, 156)}
_ELK_OTHER = {0x82: "sets a timer", 0x83: "sets the clock"}


def _elk_pattern(form, loose=False):
    parts = re.findall("..", form)
    # Bytes 1 and 7 differ between models and between programs; the protocol notes call both without effect.
    if loose and len(parts) == 9 and parts[0] == "7E":
        parts[1] = parts[7] = "??"
    return re.compile(b"".join(b"." if p == "??" else b"(.)" if p[1] == "." else re.escape(bytes.fromhex(p)) for p in parts), re.S)


def _elk_read():
    models = []
    for line in _ELK_MODELS.strip().splitlines():
        words = line.split()
        if line[0] != " ":
            name, handle, *more = words[:6]
            words = words[6:]
            models.append((name.replace("_", " "), None if handle == "-" else int(handle), *more[:3], int(more[3]), {}))
        models[-1][6].update(word.split("=") for word in words)
    return models


class Elk(_Link):
    """An ELK-BLEDOM strip or one of its relatives. elkbledom models.json (all of it), definitions.json; the choice of the model is
    model.py L149-222, the messages elkbledom.py L304-306, L544-694, L870; meaning of the bytes also FergusInLondon PROTCOL.md.

    Decided: only the bytes of exactly this model count. If just the bytes 1 or 7 differ, the light obeys and it is noted in `wrong`;
    everything else is ignored and noted. The "query" is a brightness message or an unknown one, gets no answer and is noted. Only on
    and off change the power. A "MELK" ignores everything until it got its greeting, on each connection (README L276-285); its last
    greeting switches it off (elkbledom.py L870). An "ELK-BLEDDM" drops what comes less than 0.25 s after the last message (L36-40).
    """

    def __init__(self, name="ELK-BLEDOM", handle=None):
        super().__init__()
        found = [m for m in _elk_read() if name.lower().startswith(m[0].lower())]
        if not found:
            raise ValueError(f"no model of the source begins like {name}")
        generic = [m for m in found if m[1] is None]
        if handle is None:  # detect_model: the longest name, rather one without a handle
            found = sorted(generic or found, key=lambda m: -len(m[0]))
        else:  # detect_model_by_handle: this handle, else the first in the file without one
            found = [m for m in found if m[1] == handle] or generic or found
        self.name, self.handle, write, notify, self.effects, self.fastest, self.forms = found[0]
        self.characteristics = {write, notify}
        self.on, self.color, self.level, self.white, self.effect, self._last = False, (255, 255, 255), 100, False, 0, -9.0
        self.close()
        self.closed = False

    def close(self):
        super().close()
        self._missing = {k for k in self.forms if k.startswith("hello") and "h." not in self.forms[k]}  # the clock isn't needed

    def _find(self, m, loose=False):
        order = ("on", "off", "color", "level", "white", "temp", "effect", "speed", *self.forms)
        for name in order:
            form = self.forms.get(name)
            match = form and name != "query" and _elk_pattern(form, loose).fullmatch(m)
            if match:
                letters = [p[0] for p in re.findall("..", form) if p[1] == "."]
                return name, dict(zip(letters, (v[0] for v in match.groups())))
        return None, {}

    def _foreign(self, m):
        if len(m) > 2 and m[2] in _ELK_OTHER:
            return _ELK_OTHER[m[2]]
        others = [o[0] for o in _elk_read() if any(_elk_pattern(form).fullmatch(m) for form in o[6].values())]
        return f"a message of {others[0]}, not of {self.name}" if others else "not in the source for any model"

    def _message(self, m, sure):
        early, self._last = self.name == "ELK-BLEDDM" and time.monotonic() - self._last < 0.25, time.monotonic()
        if early:
            return "came less than 0.25 s after the last message, this model drops it"
        (name, values), note = self._find(m), None
        if m and m == bytes.fromhex(self.forms.get("query", "")):
            note = "the query, which is a brightness message or an unknown one"
            if name is None:
                return note
        elif name is None:
            (name, values), note = self._find(m, True), "byte 1 or 7 is that of another model"
            if name is None:
                return self._foreign(m)
        if name.startswith("hello"):
            self._missing.discard(name)
            self.on = self.on and m != b"\x7e\x04\x04"
            return "sets the clock" if values else note
        if self._missing:
            return "before the greeting this model needs on each connection"
        value = values.get("i", values.get("v", 0))
        if name in ("on", "off"):
            self.on = name == "on"
        elif name == "color":
            self.color, self.white, self.effect = (values["r"], values["g"], values["b"]), False, 0
        elif name in ("level", "white") and "i" in values:
            if value > 100 and not note:
                return f"brightness {value} is out of 0 to 100"
            self.level = min(value, 100)
            if name == "white" and not (m[0] in (0x7E, 0x7B) and m[2] == 1):  # command 01 is the brightness, whatever its name
                self.white, self.effect = True, 0
        elif name == "temp" and "w" in values:
            if values["w"] + values["c"] != 100:
                return "warm and cold white don't add up to 100"
            self.white, self.effect = True, 0
        elif name == "effect" and "v" in values:
            if value not in _ELK_EFFECTS[self.effects]:
                return f"effect {value} is not in the source's list for this model"
            self.effect = value or 256
        elif name == "speed" and "v" in values:
            if value > self.fastest:
                return f"speed {value} is above {self.fastest}"
        else:
            return "moves a motor, or has a placeholder the source left in place of a value"
        return note

    def shown(self):
        if not self.on:
            return BLACK
        plain = self.white or self.effect or "color" not in self.forms
        return _light((1, 1, 1) if plain else [c / 255 for c in self.color], 0, self.level / 100)


# Messages whose effect is known without this file: quoted from the sources, or put together by hand from their descriptions.
# Class, model (the arguments of the class), what the message does, the message, where it is from.
_ON = 'state={"power": True}'
_FL, _BX, _EL = "flux_led protocol.py", "UniLED banlanx_6xx.py", "elkbledom models.json"
KNOWN = [
    ("Wiz", 'state={"state": True}', "all colors full at 50 percent: gray 0.5",
     '{"method":"setPilot","params":{"r":255,"g":255,"b":255,"dimming":50}}', "pywizlight README L463-465, quoted"),
    ("Wiz", 'state={"state": True}', "off", '{"method": "setPilot", "params": {"state": false}}', "pywizlight bulb.py L898, quoted"),
    ("Wiz", "", "search: answered with the bulb's mac", '{"method":"registration","params":{"phoneMac":"AAAAAAAAAAAA","register":false,'
     '"phoneIp":"1.2.3.4","id":"1"}}', "pywizlight discovery.py L21, L61, quoted"),
    ("Wiz", "", "broken JSON: refused with -32700", '{"method":"setPil', "pywizlight tests/fake_bulb.py L951"),
    ("Wiz", 'key="00112233445566778899aabbccddeeff"', "signed at 1790441723: on",
     '{"method":"setPilot","env":"pro","params":{"state":true,"sigTs":1790441723},"hmac":"vARMv4JpVsxYabcBovABd25ISBzYT8+71v0CUtpU1sg="}',
     "pywizlight tests/test_signing.py L26-36, quoted"),
    ("Wiz", 'key="00112233445566778899aabbccddeeff"', "not signed: refused with -32602, stays off",
     '{"method":"setPilot","params":{"state":true}}', "pywizlight README L354-364"),
    ("Wiz", "", "restart: must be noted as wrong", '{"method": "reboot", "params": {}}', "pywizlight bulb.py L906, quoted"),

    ("MagicHome", 'model=0x45, version=4, state={"mode": 0x21, "red": 1, "green": 0x19, "blue": 0x50}',
     "question: answered 81 45 23 61 21 10 01 19 50 00 04 00 f0 d9", "81 8a 8b 96", "flux_led tests/test_sync.py L54, L118, quoted"),
    ("MagicHome", "model=0x45, version=4", "color 01 19 50, kept", "31 01 19 50 00 f0 0f 9a", "flux_led tests/test_sync.py L134, quoted"),
    ("MagicHome", "model=0x25, version=4", "effect 38 at delay 10", "61 38 10 0f b8", "flux_led tests/test_sync.py L570, quoted"),
    ("MagicHome", "model=0x33, version=9", "off, answered 0f 71 24 a4", "71 24 0f a4", "flux_led tests/test_sync.py L203, quoted"),
    ("MagicHome", 'model=0x33, version=9, state={"power": False}', "red, not kept, turns the light on", "41 ff 00 00 00 00 0f 4f",
     _FL + " L1073-1114, by hand: 41+ff+0f = 14f"),
    ("MagicHome", 'model=0x33, version=3, state={"power": False}', "red, kept, the light stays off", "31 ff 00 00 00 00 0f 3f",
     _FL + " L431-434 and models_db.py (0x33 before version 6), by hand"),
    ("MagicHome", "model=0xA3, version=1", "red, wrapped",
     "b0 b1 b2 b3 00 01 01 1f 00 0d 41 01 ff 00 00 00 00 00 06 ff 00 00 46 80", _FL + " L2311, quoted"),
    ("MagicHome", "model=0x1C, version=1", "cold white at half", "b0 b1 b2 b3 00 01 01 9f 00 09 35 b1 64 32 00 00 00 03 7f 6e",
     _FL + " L2576, quoted"),
    ("MagicHome", "model=0x01, version=1", "color 90 fa 77 of the first generation", "56 90 fa 77 aa", _FL + " L886-895, quoted"),
    ("MagicHome", "model=0x33, version=9", "power after a power cut: noted as wrong", "31 f0 f0 f0 f0 f0 e1", _FL + " L671, quoted"),
    ("MagicHome", "model=0x33, version=9", "order of colors: must be noted as wrong", "62 00 02 0f 73", _FL + " L1206, quoted"),

    ("Sp6xx", "", "question: answered with 53 bytes, type 05 at offset 19", "53 02 00 01 00 01 01", _BX + " L1144, L946-1077, by hand"),
    ("Sp6xx", "", "off", "53 50 00 01 00 01 00", _BX + " L1230-1234, by hand"),
    ("Sp6xx", "", "red at level 128", "53 52 00 01 00 04 ff 00 00 80", _BX + " L1267-1275, by hand"),
    ("Sp6xx", "", "color level 51: a fifth", "53 51 00 01 00 02 00 33", _BX + " L1256-1265, by hand"),
    ("Sp6xx", "model=0x23", "mode static white", "53 53 00 01 00 02 02 01", _BX + " L1344, by hand"),
    ("Sp6xx", "", "order of colors: must be noted as wrong", "53 6b 00 01 00 01 02", _BX + " L921-930, L1509, by hand"),

    ("Elk", 'name="ELK-BLEDOM"', "on", "7e 00 04 f0 00 01 ff 00 ef", _EL + " L141-153"),
    ("Elk", 'name="ELK-BLEDOM"', "red", "7e 00 05 03 ff 00 00 00 ef", _EL + " L153"),
    ("Elk", 'name="ELK-BLEDOM", handle=13', "blue, with this handle's fill bytes", "7e 07 05 03 00 00 ff 0a ef", _EL + " L131"),
    ("Elk", 'name="JACKYLED"', "green: this model has blue before green", "7e 07 05 03 00 00 ff 00 ef", _EL + " L294"),
    ("Elk", 'name="ELK-BTC"', "brightness 50", "7e 00 01 32 00 00 00 00 ef", _EL + " L16"),
    ("Elk", 'name="ELK-BULB2"', "off: with the bytes that are on for ELK-BULB", "7e 00 04 01 00 00 00 00 ef", _EL + " L500-522"),
    ("Elk", 'name="ELK-BLEDOM"', "color of XROCKER: ignored and noted", "7b ff 05 03 ff 00 00 ff bf", _EL + " L316"),
]


def selfcheck():
    """Send every message of KNOWN to its light and compare with what it is known to do."""
    here, everybody = "127.0.0.61", "127.0.0.255"
    clock = {"signed": 1790441723}

    def run(known):
        kind, model, words, message, _ = known
        lamp = eval(f"{kind}({'here, everybody, ' if kind in ('Wiz', 'MagicHome') else ''}{model})", globals(), locals() | {
            "here": here, "everybody": everybody})
        try:
            if kind == "Wiz":
                lamp.now = lambda: clock.get(words.split()[0], time.time())
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.settimeout(2)
                    s.sendto(message.encode(), (everybody if words.startswith("search") else here, 38899))
                    answer, sender = s.recvfrom(2048)
                assert sender == (here, 38899), sender
                return lamp, json.loads(answer)
            data = bytes.fromhex(message)
            if kind == "MagicHome":
                with socket.create_connection((here, 5577), 2) as s:
                    s.sendall(data[:3])  # half a message, then the rest
                    time.sleep(0.02)
                    s.sendall(data[3:])
                    s.settimeout(0.15)
                    try:
                        return lamp, s.recv(100)
                    except socket.timeout:
                        return lamp, None
            if kind == "Elk":
                lamp.on = words != "on"
            lamp.send(data)
            return lamp, lamp.receive(0)
        finally:
            (lamp.stop if kind in ("Wiz", "MagicHome") else lamp.close)()

    def near(lamp, *rgb):
        return all(abs(a - b) < 0.005 for a, b in zip(lamp.shown(), rgb))

    checks = [
        lambda l, a: near(l, .5, .5, .5) and a == {"method": "setPilot", "env": "pro", "result": {"success": True}} and not l.wrong,
        lambda l, a: l.shown() == BLACK and not l.wrong,
        lambda l, a: a["result"]["mac"] == l.mac and not l.wrong,
        lambda l, a: a == {"env": "pro", "error": {"code": -32700, "message": "Parse error"}} and len(l.wrong) == 1,
        lambda l, a: l.pilot["state"] is True and "sigTs" in a["result"] and not l.wrong,
        lambda l, a: l.pilot["state"] is False and a["error"]["code"] == -32602 and len(l.wrong) == 1,
        lambda l, a: len(l.wrong) == 1,
        lambda l, a: a == bytes.fromhex("814523612110011950000400f0d9") and not l.wrong,
        lambda l, a: near(l, 1 / 255, 25 / 255, 80 / 255) and len(l.stored) == 1 and not l.wrong,
        lambda l, a: l.state["pattern"] == 0x38 and l.state["speed"] == 0x10 and not l.wrong,
        lambda l, a: l.shown() == BLACK and a == bytes.fromhex("0f7124a4") and not l.wrong,
        lambda l, a: near(l, 1, 0, 0) and not l.stored and not l.wrong,
        lambda l, a: l.shown() == BLACK and l.state["red"] == 255 and len(l.stored) == 1 and not l.wrong,
        lambda l, a: near(l, 1, 0, 0) and not l.stored and not l.wrong,
        lambda l, a: near(l, .5, .5, .5) and l.state["warm"] == 0 and not l.wrong,
        lambda l, a: near(l, 0x90 / 255, 0xFA / 255, 0x77 / 255) and not l.wrong,
        lambda l, a: len(l.wrong) == 1 and len(l.heard) == 1 and not l.stored,
        lambda l, a: len(l.wrong) == 1,
        lambda l, a: len(a) == 53 and a[1] == 2 and a[5] == 47 and a[19] == 5 and a[29] == 1 and a[32] == 1 and not l.wrong,
        lambda l, a: l.shown() == BLACK and not l.wrong,
        lambda l, a: near(l, .502, 0, 0) and not l.wrong,
        lambda l, a: near(l, .2, .2, .2) and not l.wrong,
        lambda l, a: l.state["mode"] == 2 and near(l, 1, 1, 1) and not l.wrong,
        lambda l, a: len(l.wrong) == 1,
        lambda l, a: l.on and not l.wrong,
        lambda l, a: near(l, 1, 0, 0) and not l.wrong,
        lambda l, a: near(l, 0, 0, 1) and not l.wrong,
        lambda l, a: near(l, 0, 1, 0) and not l.wrong,
        lambda l, a: near(l, .5, .5, .5) and not l.wrong,
        lambda l, a: not l.on and not l.wrong,
        lambda l, a: near(l, 1, 1, 1) and len(l.wrong) == 1,
    ]
    assert len(checks) == len(KNOWN)
    for known, check in zip(KNOWN, checks):
        lamp, answer = run(known)
        assert check(lamp, answer), (known, answer, lamp.shown(), lamp.wrong, getattr(lamp, "state", None))
    print(f"{len(KNOWN)} known messages do what the sources say")


if __name__ == "__main__":
    selfcheck()
